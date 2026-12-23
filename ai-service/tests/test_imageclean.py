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


def shadowed_page():
    """Thin grey text lines on a page that goes from white to dark grey, like a scan with a shadow."""
    image = np.full((1000, 800), 255, np.float32)
    for y in range(120, 880, 60):
        image[y:y + 5, 100:700] = 70
    ramp = np.linspace(1.0, 0.3, 800, dtype=np.float32)[None, :]
    return (image * ramp).astype(np.uint8)


def test_flatten_gives_black_and_white_and_keeps_the_text_in_the_shadow():
    scan = shadowed_page()
    flat = imageclean.flatten(scan)
    assert set(np.unique(flat)) <= {0, 255}
    # the text is black and the paper white, on the bright side and on the dark side
    for x in (150, 650):
        assert flat[122, x] == 0 and flat[100, x] == 255 and flat[150, x] == 255
    # one threshold for the whole page turns the dark side of the paper black: the text is lost
    plain = cv2.threshold(scan, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    assert plain[100, 650] == 0
    assert (flat[:, 700:] == 0).mean() < 0.01


def test_flattened_works_on_pillow_images_and_leaves_the_size():
    Image = pytest.importorskip("PIL.Image")
    result = imageclean.flattened(Image.fromarray(shadowed_page()))
    assert result.size == (800, 1000)
    assert set(np.unique(np.asarray(result))) <= {0, 255}


def test_a_level_fold_line_does_not_hide_the_tilt():
    # the scans fold line stays level while the page is tilted: the tilt is still found (D14, D119, D125)
    folded = page(3)
    folded[495:499, :] = 0
    assert imageclean.tilt(folded) == pytest.approx(-3, abs=0.5)


def test_even_takes_out_a_shadow_and_keeps_grey():
    shadowed = page(0).astype(np.int16)
    shadowed[:, 400:] -= 80
    evened = imageclean.even(np.clip(shadowed, 0, 255).astype(np.uint8))
    assert abs(int(evened[60, 200]) - int(evened[60, 600])) < 20      # the paper is one shade again
    assert evened[129, 300] < 100 and evened[129, 600] < 100           # the writing is still dark on both sides
