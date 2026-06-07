import math
from pathlib import Path

from PyQt6.QtGui import QImageReader

from expert_system import run_app


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent
    tree_image = base_dir / "cache" / "expert_system_tree.png"

    if not tree_image.exists():
        import tree_renderer
        tree_renderer.run_app()

    limit_mb = 64

    if tree_image.exists():
        try:
            with tree_image.open("rb") as fh:
                header = fh.read(24)

            if len(header) >= 24 and header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR":
                width = int.from_bytes(header[16:20], "big")
                height = int.from_bytes(header[20:24], "big")

                if width > 0 and height > 0:
                    #4 байта на пиксель + 50% запас
                    estimated_bytes = width * height * 4
                    limit_mb = max(64, math.ceil((estimated_bytes * 1.5) / (1024 * 1024)))
        except OSError:
            pass # Риск, что дерево может не загрузиться(нехватка памяти)

    QImageReader.setAllocationLimit(limit_mb)
    raise SystemExit(run_app())