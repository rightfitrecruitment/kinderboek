"""De mockschilder (pakket SV1, ontwerp §8.3): maten, determinisme, het opschrift buiten het tekstvak, defecten.

Alles wat de schilder maakt is *gesimuleerd*: een proefbeeld dat zegt dat het een proefbeeld is, geen illustratie.
Wat deze tests *aantoonbaar* maken: de maten kloppen met spec 04 §2.3, dezelfde seed geeft dezelfde bytes (ook in
een ander proces), het opschrift staat nooit in het vlak voor de verhaaltekst, en de bestaande metingen van de
engine (``imaging.region_tone`` en ``contrast_ratio``) vinden de defecten ``busy_text_zone`` en ``low_contrast``.
"""

from __future__ import annotations

import hashlib
import io
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kinderboek.core import taxonomy
from kinderboek.engine.imaging import contrast_ratio, region_tone, relative_luminance
from kinderboek.services import painter
from kinderboek.services.mock import MockImageProvider, paint_spec_for
from kinderboek.services.painter import (
    DEFECTS,
    IMAGE_SIZES,
    IVORY,
    MARK_MAX_HEIGHT,
    MOCK_MARK,
    MOCK_MASTER_MARK,
    PaintSpec,
    mock_size,
    paint,
)
from kinderboek.services.testing import no_network
from kinderboek.services.types import CallContext, ImageRequest, request_hash


@pytest.fixture(autouse=True)
def _geen_netwerk():
    with no_network():
        yield


#: De tekstkleur van de Master (#503C2C), kanalen 0..1 zoals ``relative_luminance`` ze wil.
TEXT_COLOR = (0x50 / 255, 0x3C / 255, 0x2C / 255)
#: De rand van de bordjes met het opschrift en het label (``painter._paint_mark``).
OUTLINE = (40, 40, 40)
#: De rustige zone van de Master plus de geschilderde overgang (fracties van de breedte).
QUIET_RIGHT = taxonomy.MASTER_QUIET_ZONE_RIGHT / 100
TRANSITION = 0.05
SEED = "p1/scene_art/spread:3/art/0#" + "ab" * 32 + "#1"


def _open(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def _runs(flags) -> list[tuple[int, int]]:
    """Aaneengesloten stukken waar ``flags`` waar is: [(begin, eind)], het eind niet meegerekend."""
    runs: list[tuple[int, int]] = []
    start = None
    for index, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            runs.append((start, index))
            start = None
    return runs


def _plates(image: Image.Image) -> list[tuple[int, int, int, int]]:
    """De bordjes (opschrift, label) als (links, boven, rechts, onder) in beeldpunten, de rand meegerekend.

    Zuiver wit komt alleen op de bordjes voor: achtergrond, vlakken, zon en het ivoren vlak hebben altijd een tint.
    """
    array = np.asarray(image)
    white = (array == 255).all(axis=2)
    plates = []
    for top, bottom in _runs(white.any(axis=1)):
        columns = np.flatnonzero(white[top:bottom].any(axis=0))
        left, right = int(columns[0]), int(columns[-1]) + 1
        edge_rows = (array[:, left:right] == OUTLINE).all(axis=2).all(axis=1)
        while top > 0 and edge_rows[top - 1]:
            top -= 1
        while bottom < len(edge_rows) and edge_rows[bottom]:
            bottom += 1
        edge_columns = (array[top:bottom] == OUTLINE).all(axis=2).all(axis=0)
        while left > 0 and edge_columns[left - 1]:
            left -= 1
        while right < len(edge_columns) and edge_columns[right]:
            right += 1
        plates.append((left, top, right, bottom))
    return plates


def _overlap(first, second) -> bool:
    return first[0] < second[2] and second[0] < first[2] and first[1] < second[3] and second[1] < first[3]


def _spread_region(size: tuple[int, int], zone: dict) -> tuple[float, float, float, float]:
    """Een vak van de dubbele pagina (procenten) in fracties van het hele beeld, na bijsnijden tot 2:1 (midden)."""
    width, height = size
    kept = width / 2
    offset = (height - kept) / 2
    return (zone["left"] / 100, (offset + zone["top"] / 100 * kept) / height,
            zone["right"] / 100, (offset + zone["bottom"] / 100 * kept) / height)


def _request(image_size: str, *, task: str = "scene_art", target: str = "spread:3") -> ImageRequest:
    return ImageRequest(task=task, prompt="Een fictief kind plant een boom in de tuin.", aspect_ratio="16:9",
                        image_size=image_size, metadata={"target": target, "attempt": "1"})


def _context(request: ImageRequest, attempt_no: int = 1) -> CallContext:
    return CallContext("p1/scene_art/spread:3/art/0", "art", attempt_no, "illustrator", request_hash(request))


# ---------------------------------------------------------------------------------------------------------------
# Acceptatie (ontwerp §9.3, pakket SV1)
# ---------------------------------------------------------------------------------------------------------------


def test_sizes_4k_2k():
    assert mock_size("16:9", "4K") == (5440, 3060)
    assert mock_size("16:9", "2K") == (2720, 1530)
    # de hele tabel van spec 04 §2.3: zeven verhoudingen, vier formaten, en elke maat past bij haar verhouding
    assert len(IMAGE_SIZES) == 28
    for (aspect, image_size), (width, height) in IMAGE_SIZES.items():
        across, down = (int(part) for part in aspect.split(":"))
        assert abs(width / height - across / down) < 0.01 * across / down, (aspect, image_size)
    for aspect in {aspect for aspect, _ in IMAGE_SIZES}:
        widths = [IMAGE_SIZES[(aspect, name)][0] for name in ("1K", "2K", "4K", "8K")]
        assert widths == sorted(widths) and len(set(widths)) == 4

    provider = MockImageProvider()
    for image_size, expected in (("4K", (5440, 3060)), ("2K", (2720, 1530))):
        direct = _open(paint(PaintSpec(*expected, seed="maat#" + image_size, label="spread 3")))
        assert (direct.format, direct.mode, direct.size) == ("PNG", "RGB", expected)
        assert direct.info.get("srgb") == 0  # het sRGB-blok: de kleuren zijn sRGB
        assert direct.info.get("mock") == "1" and direct.info.get("mock-mark") == MOCK_MARK
        # en via de mock-beeldprovider: precies dezelfde maat, herkenbaar als mock, kosten nul
        request = _request(image_size)
        response = provider.generate(request, _context(request))
        assert (response.outcome, response.image_mime, response.served_model) == ("image", "image/png",
                                                                                 "mock-painter-1")
        assert response.cost_micros == 0 and response.usage.images_out == 1
        made = _open(response.image)
        assert (made.format, made.mode, made.size) == ("PNG", "RGB", expected)
        assert made.info.get("srgb") == 0 and made.info.get("mock-label") == "spread 3"

    # elke andere verhouding uit de tabel op 1K: precies die maat (2K, 4K en 8K rekenen hetzelfde, maar duren langer)
    for (aspect, image_size), expected in IMAGE_SIZES.items():
        if image_size == "1K":
            assert _open(paint(PaintSpec(*expected, seed=aspect, label="kaft"))).size == expected
    # een verhouding zonder bekende pixelmaat of een onbekend formaat: een duidelijke fout, geen gok
    with pytest.raises(ValueError, match="2:3"):
        mock_size("2:3", "2K")
    with pytest.raises(ValueError):
        mock_size("16:9", "3K")


def test_bytes_differ_per_seed():
    size = mock_size("16:9", "1K")
    first = paint(PaintSpec(*size, seed="a#1", label="spread 3"))
    assert paint(PaintSpec(*size, seed="a#1", label="spread 3")) == first  # zelfde seed: dezelfde bytes
    other = paint(PaintSpec(*size, seed="a#2", label="spread 3"))
    assert other != first
    # niet alleen het tekstveld met de seed verschilt: de beeldpunten zelf, en flink (de illustratiekant)
    changed = (np.asarray(_open(first)) != np.asarray(_open(other))).any(axis=2)
    assert changed.mean() > 0.3
    # tien seeds, tien verschillende beelden
    hashes = {hashlib.sha256(np.asarray(_open(paint(PaintSpec(*size, seed=f"s{n}", label="spread 3")))).tobytes())
              .hexdigest() for n in range(10)}
    assert len(hashes) == 10

    # in een ander proces, met een andere PYTHONHASHSEED: precies dezelfde bytes
    code = ("import hashlib; from kinderboek.services.painter import PaintSpec, paint; "
            f"print(hashlib.sha256(paint(PaintSpec({size[0]}, {size[1]}, seed='a#1', label='spread 3')))"
            ".hexdigest())")
    source_root = str(Path(painter.__file__).resolve().parents[2])
    env = {**os.environ, "PYTHONHASHSEED": "12345",
           "PYTHONPATH": source_root + os.pathsep + os.environ.get("PYTHONPATH", "")}
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120,
                            check=True)
    assert result.stdout.strip() == hashlib.sha256(first).hexdigest()

    # de mock-beeldprovider: seed = sleutel # vingerafdruk # herhaling (§8.3), dus elke herhaling een ander beeld
    provider = MockImageProvider()
    request = _request("1K")
    spec = paint_spec_for(request, _context(request, attempt_no=2))
    assert spec.seed == f"p1/scene_art/spread:3/art/0#{request_hash(request)}#2"
    attempt_1 = provider.generate(request, _context(request, attempt_no=1)).image
    attempt_2 = provider.generate(request, _context(request, attempt_no=2)).image
    assert attempt_1 != attempt_2
    assert provider.generate(request, _context(request, attempt_no=1)).image == attempt_1
    assert (np.asarray(_open(attempt_1)) != np.asarray(_open(attempt_2))).any(axis=2).mean() > 0.3


def test_mark_outside_text_zone():
    cases = [(mock_size("16:9", name), True) for name in ("1K", "2K", "4K")]
    cases += [(mock_size("4:3", "2K"), False), ((1360, 765), True)]  # wrong_aspect en low_resolution (§8.3)
    for size, is_spread in cases:
        width, height = size
        image = _open(paint(PaintSpec(width, height, seed=SEED, label="spread 3")))
        array = np.asarray(image)
        plates = _plates(image)
        assert len(plates) == 2, size  # het opschrift en daaronder het label
        mark, label = plates
        # het opschrift: hooguit 4 % van de beeldhoogte, rechtsonder; het label kleiner, eronder, rechts gelijk
        assert mark[3] - mark[1] <= MARK_MAX_HEIGHT * height, size
        assert (mark[0] + mark[2]) / 2 > 0.5 * width and (mark[1] + mark[3]) / 2 > 0.5 * height, size
        assert label[1] >= mark[3] and label[2] == mark[2] and label[3] - label[1] < mark[3] - mark[1], size
        # er staat echt tekst op het bordje (donkere letters binnen de rand), en het PNG-veld zegt wat
        inner = array[mark[1] + 3 * (mark[3] - mark[1]) // 10: mark[3] - 3 * (mark[3] - mark[1]) // 10,
                      mark[0] + 6: mark[2] - 6]
        assert (inner.max(axis=2) < 90).sum() > 20, size
        assert image.info["mock-mark"] == MOCK_MARK and "MOCK" in image.info["mock-mark"]
        for plate in plates:
            # buiten het ivoren vlak met zijn overgang, en dus buiten het tekstvak van de Master (6-32 %)
            assert plate[0] >= math.ceil((QUIET_RIGHT + TRANSITION) * width), size
            assert plate[0] > taxonomy.MASTER_TEXT_ZONE["right"] / 100 * width, size
            if is_spread:
                # blijft zichtbaar na het bijsnijden tot 2:1 en het wegsnijden van de afloop (ruim 1 %)
                kept, offset = width / 2, (height - width / 2) / 2
                assert plate[1] >= offset + 0.02 * kept and plate[3] <= offset + 0.98 * kept, size
                assert plate[2] <= 0.99 * width, size
        # het ivoren vlak is volkomen effen: geen letter, geen opschrift, geen ruis
        zone = array[:, : math.ceil(QUIET_RIGHT * width) - 1]
        assert (zone == IVORY).all(), size

    # ligt het vlak rechts, dan wijkt het opschrift uit naar links (nooit erin)
    size = mock_size("16:9", "2K")
    image = _open(paint(PaintSpec(*size, seed=SEED, label="kaft", ivory_zone=(0.62, 0.0, 1.0, 1.0))))
    plates = _plates(image)
    assert len(plates) == 2 and all(plate[2] <= math.floor(0.62 * size[0]) for plate in plates)
    assert (np.asarray(image)[:, math.ceil(0.62 * size[0]) + 1:] == IVORY).all()
    # een referentie zonder ivoren vlak houdt het opschrift; een master zegt dat hij een mock is
    reference = _open(paint(PaintSpec(*size, seed=SEED, label="ref CHILD-MAIN", ivory_zone=None)))
    assert len(_plates(reference)) == 2 and reference.info["mock-label"] == "ref CHILD-MAIN"
    master = _open(paint(PaintSpec(*size, seed=SEED, label="MOCK-VIS-S01", mark=MOCK_MASTER_MARK)))
    assert master.info["mock-mark"] == "MOCK – geen echte master" and len(_plates(master)) == 2
    # geen plek buiten het vlak: een fout, nooit een opschrift in het tekstvlak
    with pytest.raises(ValueError, match="MOCK"):
        paint(PaintSpec(*size, seed=SEED, label="spread 3", ivory_zone=(0.0, 0.0, 1.0, 1.0)))
    # en een opschrift dat niet zegt dat het een mock is, bestaat niet
    with pytest.raises(ValueError, match="MOCK"):
        PaintSpec(*size, seed=SEED, label="spread 3", mark="Een echte illustratie")


def test_defects():
    size = mock_size("16:9", "2K")
    width, height = size
    images = {defect: _open(paint(PaintSpec(*size, seed=SEED, label="spread 3", defect=defect)))
              for defect in DEFECTS}
    for defect, image in images.items():
        assert image.info.get("mock-defect", "") == defect  # de mock-vision leest het defect hier
    region = _spread_region(size, taxonomy.MASTER_TEXT_ZONE)  # het tekstvak van de Master na de uitsnede
    tones = {defect: region_tone(image, region) for defect, image in images.items()}
    text = relative_luminance(TEXT_COLOR)
    contrast = {defect: contrast_ratio(text, tone.luminance) for defect, tone in tones.items()}

    # zonder defect: licht, volkomen effen en ruim contrast met de tekstkleur
    assert tones[""].variation == 0.0 and tones[""].lightness > 90 and contrast[""] >= 7
    # busy_text_zone: de meting van de tekstzone ziet een grote spreiding (grove ruis overleeft het verkleinen)
    assert tones["busy_text_zone"].variation >= 15
    # low_contrast: effen, maar het contrast met #503C2C zakt onder elke leesbaarheidsdrempel (WCAG: 3 en 4,5)
    assert tones["low_contrast"].variation == 0.0 and contrast["low_contrast"] < 2
    # letters: het tekstvlak blijft onaangeroerd; alleen de mock-vision "ziet" de letters, via het PNG-veld
    assert tones["letters"] == tones[""]

    plain = np.asarray(images[""])
    border = math.ceil((QUIET_RIGHT + TRANSITION) * width)
    for defect in ("busy_text_zone", "low_contrast"):
        changed = (np.asarray(images[defect]) != plain).any(axis=2)
        columns = np.flatnonzero(changed.any(axis=0))
        assert columns.size and columns[-1] < border, defect  # alleen in het vlak en zijn overgang
    changed = (np.asarray(images["letters"]) != plain).any(axis=2)
    rows, columns = np.flatnonzero(changed.any(axis=1)), np.flatnonzero(changed.any(axis=0))
    assert rows.size, "er zijn geen lettervormen bijgekomen"
    letters_box = (int(columns[0]), int(rows[0]), int(columns[-1]) + 1, int(rows[-1]) + 1)
    assert letters_box[0] >= border  # rechts van het ivoren vlak en de overgang
    assert letters_box[3] - letters_box[1] >= 0.06 * height  # groot genoeg om als letters op te vallen
    assert not any(_overlap(letters_box, plate) for plate in _plates(images["letters"]))

    # een defect van het tekstvlak zonder tekstvlak bestaat niet; letters kunnen ook zonder vlak
    for defect in ("busy_text_zone", "low_contrast"):
        with pytest.raises(ValueError, match=defect):
            PaintSpec(*size, seed=SEED, label="ref K", ivory_zone=None, defect=defect)
    no_zone = _open(paint(PaintSpec(*size, seed=SEED, label="ref K", ivory_zone=None, defect="letters")))
    assert no_zone.info["mock-defect"] == "letters"
    with pytest.raises(ValueError):
        PaintSpec(*size, seed=SEED, label="spread 3", defect="vlekken")


def test_paint_spec_refuses_unclear_input():
    good = {"width": 1344, "height": 756, "seed": "s", "label": "spread 3"}
    PaintSpec(**good)
    bad = [
        {"width": 63}, {"height": True}, {"width": 1344.0}, {"width": 20000, "height": 20000},
        {"seed": ""}, {"seed": 3}, {"label": "spread é"}, {"label": "x" * 81}, {"label": "regel\nregel"},
        {"mark": "MOCK – geen échte illustratie"}, {"mark": "MOCK " + "x" * 80}, {"mark": "proefbeeld"},
        {"ivory_zone": (0.4, 0.0, 0.3, 1.0)}, {"ivory_zone": (0.0, 0.0, 1.2, 1.0)}, {"ivory_zone": (0.0, 0.0, 0.5)},
        {"ivory_zone": (0.0, 0.0, True, 1.0)},
    ]
    for change in bad:
        with pytest.raises(ValueError):
            PaintSpec(**{**good, **change})
    with pytest.raises(TypeError):
        paint({"width": 1344})
    # het grootste formaat uit de tabel past binnen de grens van de schilder
    assert max(width * height for width, height in IMAGE_SIZES.values()) <= painter.MAX_PIXELS
