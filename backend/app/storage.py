import io
import posixpath
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from fastapi import HTTPException, Request
from lxml import etree
from PIL import Image, ImageOps, UnidentifiedImageError

from .config import config

EPUB_MIME = b"application/epub+zip"
MAX_ARCHIVE_ITEMS = 4096
MAX_ARCHIVE_EXPANSION = 1024 * 1024**2
MAX_XML = 8 * 1024**2

CONTAINER = "urn:oasis:names:tc:opendocument:xmlns:container"
OPF = "http://www.idpf.org/2007/opf"
DC = "http://purl.org/dc/elements/1.1/"
TEXT_SUFFIXES = {".xhtml", ".html", ".htm"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif"}

HTML_TAGS = {
    "html", "head", "title", "meta", "body", "main", "section", "article", "aside", "nav", "header", "footer",
    "div", "p", "span", "a", "abbr", "b", "bdi", "bdo", "i", "u", "em", "strong", "small", "sub", "sup", "s",
    "del", "cite", "q", "br", "hr", "wbr", "h1", "h2", "h3", "h4", "h5", "h6",
    "ul", "ol", "li", "dl", "dt", "dd", "blockquote", "pre", "code", "kbd", "samp", "var",
    "img", "figure", "figcaption", "table", "caption", "thead", "tbody", "tfoot", "tr", "th", "td", "colgroup", "col",
    "ruby", "rt", "rp", "time", "dfn", "mark", "address",
}
TEXT_ATTRIBUTES = {"id", "class", "lang", "dir", "title", "alt", "width", "height", "colspan", "rowspan", "type", "role"}


@dataclass
class BookInfo:
    title: str
    author: str
    cover_path: str | None


def archive_error() -> HTTPException:
    return HTTPException(422, "Die EPUB-Datei ist beschädigt oder enthält nicht unterstützte Inhalte.")


def valid_member(name: str) -> bool:
    return bool(name) and not name.startswith("/") and "\\" not in name and not any(
        part in {"", ".", ".."} for part in name.rstrip("/").split("/")
    ) and not any(ord(character) < 32 for character in name)


def resolve_member(base: str, link: str) -> str | None:
    try:
        parsed = urlsplit(link)
    except ValueError:
        return None
    if parsed.scheme or parsed.netloc or parsed.query or parsed.path.startswith("/") or not parsed.path:
        return None
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(base), unquote(parsed.path)))
    return joined if valid_member(joined) else None


def xml(archive: ZipFile, name: str):
    if archive.getinfo(name).file_size > MAX_XML:
        raise archive_error()
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, recover=False)
    root = etree.fromstring(archive.read(name), parser=parser)
    if root.getroottree().docinfo.internalDTD is not None and root.getroottree().docinfo.internalDTD.entities():
        raise archive_error()
    return root


def package(archive: ZipFile):
    root = xml(archive, "META-INF/container.xml")
    rootfile = root.find(f".//{{{CONTAINER}}}rootfile")
    opf_name = rootfile.get("full-path", "") if rootfile is not None else ""
    if not valid_member(opf_name):
        raise archive_error()
    opf = xml(archive, opf_name)
    return opf_name, opf


def text_value(root, xpath: str) -> str:
    node = root.find(xpath)
    return " ".join("".join(node.itertext()).split())[:240] if node is not None else ""


def describe_book(archive: ZipFile, opf_name: str, opf) -> BookInfo:
    metadata = opf.find(f"{{{OPF}}}metadata")
    manifest = opf.find(f"{{{OPF}}}manifest")
    if metadata is None or manifest is None or opf.find(f"{{{OPF}}}spine") is None:
        raise archive_error()
    cover_id = next(
        (item.get("content") for item in metadata.findall(f"{{{OPF}}}meta") if item.get("name") == "cover"),
        None,
    )
    cover_path = None
    for item in manifest:
        if "cover-image" in item.get("properties", "").split() or (cover_id and item.get("id") == cover_id):
            target = resolve_member(opf_name, item.get("href", ""))
            if target and target in archive.namelist() and PurePosixPath(target).suffix.lower() in IMAGE_SUFFIXES:
                cover_path = target
                break
    return BookInfo(text_value(metadata, f"{{{DC}}}title"), text_value(metadata, f"{{{DC}}}creator"), cover_path)


def clean_xhtml(archive: ZipFile, name: str, published: set[str]) -> bytes:
    root = xml(archive, name)
    for node in list(root.iter()):
        parent = node.getparent()
        tag = etree.QName(node).localname.lower() if isinstance(node.tag, str) else ""
        if not tag or tag not in HTML_TAGS or tag == "meta":
            if parent is not None:
                parent.remove(node)
                continue
            raise archive_error()
        for key, value in list(node.attrib.items()):
            attribute = etree.QName(key).localname
            if attribute in TEXT_ATTRIBUTES:
                continue
            if tag == "a" and attribute == "href":
                if value.startswith("#") or resolve_member(name, value) in published:
                    continue
            if tag == "img" and attribute == "src":
                target = resolve_member(name, value)
                if target in published and PurePosixPath(target).suffix.lower() in IMAGE_SUFFIXES:
                    continue
            del node.attrib[key]
    return etree.tostring(root, encoding="utf-8", xml_declaration=True)


def safe_epub(source: Path, destination: Path) -> BookInfo:
    try:
        with ZipFile(source) as incoming:
            members = incoming.infolist()
            names = [entry.filename for entry in members]
            if (
                len(members) > MAX_ARCHIVE_ITEMS
                or len(set(names)) != len(names)
                or sum(item.file_size for item in members) > MAX_ARCHIVE_EXPANSION
                or any(
                    not valid_member(item.filename) or item.flag_bits & 1 or item.file_size > 32 * 1024**2
                    for item in members
                )
                or incoming.getinfo("mimetype").file_size != len(EPUB_MIME)
                or incoming.read("mimetype") != EPUB_MIME
            ):
                raise archive_error()

            opf_name, opf = package(incoming)
            book = describe_book(incoming, opf_name, opf)
            manifest = opf.find(f"{{{OPF}}}manifest")
            kept = {"META-INF/container.xml", opf_name}
            reading_documents = set()
            for item in list(manifest):
                link = item.get("href", "")
                target = resolve_member(opf_name, link)
                suffix = PurePosixPath(target or "").suffix.lower()
                if target not in names or suffix not in TEXT_SUFFIXES | IMAGE_SUFFIXES | {".ncx", ".css"}:
                    manifest.remove(item)
                    continue
                kept.add(target)
                if suffix in TEXT_SUFFIXES:
                    reading_documents.add(item.get("id"))
            spine = opf.find(f"{{{OPF}}}spine")
            for item in list(spine):
                if item.get("idref") not in reading_documents:
                    spine.remove(item)
            if not len(spine):
                raise archive_error()

            with ZipFile(destination, "w", compression=ZIP_DEFLATED) as outgoing:
                outgoing.writestr("mimetype", EPUB_MIME, compress_type=0)
                for name in sorted(kept):
                    suffix = PurePosixPath(name).suffix.lower()
                    if name == opf_name:
                        content = etree.tostring(opf, encoding="utf-8", xml_declaration=True)
                    elif name == "META-INF/container.xml":
                        content = etree.tostring(xml(incoming, name), encoding="utf-8", xml_declaration=True)
                    elif suffix in TEXT_SUFFIXES:
                        content = clean_xhtml(incoming, name, kept)
                    elif suffix == ".css":
                        content = b""
                    elif suffix == ".ncx":
                        toc = xml(incoming, name)
                        for node in toc.iter():
                            if target := node.get("src"):
                                if resolve_member(name, target) not in kept:
                                    node.attrib.pop("src")
                        content = etree.tostring(toc, encoding="utf-8", xml_declaration=True)
                    else:
                        content = incoming.read(name)
                    outgoing.writestr(name, content)
        return book
    except (BadZipFile, KeyError, etree.XMLSyntaxError, NotImplementedError, OSError, RuntimeError, ValueError):
        raise archive_error() from None


def book_cover(path: Path) -> bytes | None:
    try:
        with ZipFile(path) as archive:
            opf_name, opf = package(archive)
            info = describe_book(archive, opf_name, opf)
            if info.cover_path is None or archive.getinfo(info.cover_path).file_size > 16 * 1024**2:
                return None
            with Image.open(io.BytesIO(archive.read(info.cover_path))) as image:
                if image.width * image.height > 24_000_000:
                    return None
                image.thumbnail((600, 900))
                buffer = io.BytesIO()
                image.convert("RGB").save(buffer, "JPEG", quality=86)
                return buffer.getvalue()
    except (BadZipFile, KeyError, OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        return None


def new_temporary() -> Path:
    config.storage.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=".incoming-", dir=config.storage, delete=False) as handle:
        return Path(handle.name)


async def receive(request: Request, path: Path, limit: int) -> int:
    declared = request.headers.get("content-length")
    if declared and (not declared.isdecimal() or int(declared) > limit):
        raise HTTPException(413, "Die Datei überschreitet das eingestellte Upload-Limit.")
    received = 0
    with path.open("wb") as target:
        async for chunk in request.stream():
            received += len(chunk)
            if received > limit:
                raise HTTPException(413, "Die Datei überschreitet das eingestellte Upload-Limit.")
            target.write(chunk)
    if not received or (declared and int(declared) != received):
        raise HTTPException(422, "Die Datei ist leer oder der Upload wurde unterbrochen.")
    return received


def video_format(path: Path, filename: str):
    with path.open("rb") as file:
        header = file.read(32)
    if Path(filename).suffix.lower() != ".mp4" or len(header) < 16 or header[4:8] != b"ftyp":
        raise HTTPException(422, "Wähle eine MP4-Videodatei, idealerweise mit H.264 und AAC.")


def file_name(filename: str) -> str:
    leaf = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", leaf).strip()
    return name[:180] or "Datei"


def safe_cover(source: Path, destination: Path) -> None:
    try:
        with Image.open(source, formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 24_000_000:
                raise HTTPException(422, "Das Cover überschreitet 24 Megapixel.")
            cover = ImageOps.exif_transpose(image)
            cover.thumbnail((900, 1350))
            cover.convert("RGB").save(destination, "JPEG", quality=88)
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Wähle ein gültiges JPG-, PNG- oder WebP-Bild.") from None
