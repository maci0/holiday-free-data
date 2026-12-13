"""Keep the last complete sheet available to the browser during a rebuild."""

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image


@contextmanager
def staged_art(output: Path):
    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / output.name
        yield staged
        staged.replace(output)


def save_gallery(image: "Image.Image", output: Path) -> None:
    with staged_art(output) as staged:
        image.save(staged, lossless=True)
