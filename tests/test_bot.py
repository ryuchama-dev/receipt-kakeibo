from datetime import datetime

from kakeibo.bot import save_image


def test_save_image_by_date(tmp_path):
    path = save_image(tmp_path, b"abc", "../IMG_1.jpg", now=datetime(2026, 12, 2, 9, 5, 7))
    assert path == tmp_path / "2026" / "12" / "02" / "090507_IMG_1.jpg"
    assert path.read_bytes() == b"abc"
