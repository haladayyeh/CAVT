# ai-service/tests/test_imageclean.py
"""From the ai-service folder: python -m pytest tests/test_imageclean.py"""
import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

from ingest import imageclean  # noqa: E402


def page(angle, dark_edge=False):
    """Black bars like lines of text, turned `angle` degrees."""
    image = np.full((1000, 800), 255, np.uint8)
    for i, y in enumerate(range(120, 880, 60)):
        image[y:y + 18, 100 + 40 * (i % 4):700] = 0
    matrix = cv2.getRotationMatrix2D((400, 500), angle, 1.0)
    image = cv2.warpAffine(image, matrix, (800, 1000), borderValue=255)
    if dark_edge:
        image[:, :15] = 0
    return image


@pytest.mark.parametrize("angle", [-7, -3, 4, 9])
@pytest.mark.parametrize("dark_edge", [False, True])
def test_the_tilt_is_found_and_corrected(angle, dark_edge):
    assert imageclean.tilt(page(angle, dark_edge)) == pytest.approx(-angle, abs=0.5)
    assert abs(imageclean.tilt(imageclean.straighten(page(angle)))) < 0.5


def test_a_level_blank_or_tiny_page_is_left_alone():
    flat = page(0)
    assert imageclean.straighten(flat) is flat
    assert imageclean.tilt(np.full((300, 300), 255, np.uint8)) == 0.0
    tiny = np.zeros((3, 2), np.uint8)
    assert imageclean.straighten(tiny) is tiny


def test_clean_removes_specks():
    noisy = page(0)
    noisy[50::37, 50::41] = 0
    cleaned = imageclean.clean(noisy)
    assert set(np.unique(cleaned)) <= {0, 255}
    assert cleaned[50, 50] == 255 and cleaned[129, 300] == 0


def test_pillow_images_go_in_and_come_out():
    Image = pytest.importorskip("PIL.Image")
    flat = Image.fromarray(page(0))
    assert imageclean.straightened(flat) is flat
    turned = imageclean.straightened(Image.fromarray(page(5)))
    assert turned.size == flat.size and abs(imageclean.tilt(np.asarray(turned))) < 0.5
    assert set(np.unique(np.asarray(imageclean.cleaned(flat)))) <= {0, 255}
