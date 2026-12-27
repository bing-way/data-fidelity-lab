"""Minimal end-to-end case for markitdown PR 2756. Run with Python 3.11+."""
import io
import zipfile

from markitdown import MarkItDown, StreamInfo


def main():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ab.txt", b"Example document.")
    data = buf.getvalue()
    assert data.count(b"ab.txt") == 2
    data = data.replace(b"ab.txt", "表.txt".encode("cp932"))

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        member, = z.infolist()
        assert not member.flag_bits & 0x800
        assert z.read(member) == b"Example document."
        print("Original:", repr(member.orig_filename), "Normalized:", repr(member.filename))
    with zipfile.ZipFile(io.BytesIO(data), metadata_encoding="cp932") as z:
        assert z.namelist() == ["表.txt"]
        assert z.read("表.txt") == b"Example document."

    result = MarkItDown(enable_plugins=False).convert_stream(
        io.BytesIO(data), stream_info=StreamInfo(extension=".zip"), metadata_encoding="cp932"
    )
    print(result.markdown)
    assert "Example document." in result.markdown
    assert "## File: 表.txt" in result.markdown.splitlines()


if __name__ == "__main__":
    main()
