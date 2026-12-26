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
import PIL
import pytest
from PIL import Image, ImageDraw

from kinderboek.core import taxonomy
from kinderboek.engine.imaging import contrast_ratio, region_tone, relative_luminance
from kinderboek.services import painter
from kinderboek.services.faults import Fault, FaultScript
from kinderboek.services.mock import MockImageProvider, paint_spec_for
from kinderboek.services.painter import (
    DEFECTS,
    IMAGE_SIZES,
    IVORY,
    MARK_MAX_HEIGHT,
    MOCK_MARK,
    MOCK_MASTER_MARK,
    QUIET_ZONE_V2,
    PaintSpec,
    mock_size,
    paint,
    paint_on_base,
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
    # V2-BEELD (ronde 5a): daar komt 2:1 bij, de vaste maat van een dubbele pagina, in drie formaten (er is geen 8K:
    # 3840 is de langste rand). De tabel van Google zelf blijft precies zoals ze was: 28 maten.
    assert len([key for key in IMAGE_SIZES if key[0] != "2:1"]) == 28 and len(IMAGE_SIZES) == 31
    for (aspect, image_size), (width, height) in IMAGE_SIZES.items():
        across, down = (int(part) for part in aspect.split(":"))
        assert abs(width / height - across / down) < 0.01 * across / down, (aspect, image_size)
    for aspect in {aspect for aspect, _ in IMAGE_SIZES}:
        names = ("1K", "2K", "4K") if aspect == "2:1" else ("1K", "2K", "4K", "8K")
        widths = [IMAGE_SIZES[(aspect, name)][0] for name in names]
        assert widths == sorted(widths) and len(set(widths)) == len(names)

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


def test_two_to_one_sizes():
    """De drie maten van een dubbele pagina (ontwerp §17.6), en alle drie precies 2 op 1."""
    sizes = {name: IMAGE_SIZES[("2:1", name)] for name in ("1K", "2K", "4K")}
    assert sizes == {"1K": (1152, 576), "2K": (2048, 1024), "4K": (3840, 1920)}
    for name, (width, height) in sizes.items():
        assert width == 2 * height and width % 16 == height % 16 == 0 and max(width, height) <= 3840
        assert mock_size("2:1", name) == (width, height)
    assert ("2:1", "8K") not in IMAGE_SIZES
    with pytest.raises(ValueError, match="2:1 op 8K"):
        mock_size("2:1", "8K")
    # en zo groot komt een proefbeeld er ook uit, met het opschrift buiten het tekstvlak
    provider = MockImageProvider()
    for name in ("1K", "2K"):
        request = ImageRequest(task="scene_art", prompt="Een fictief kind plant een boom.", aspect_ratio="2:1",
                               image_size=name, metadata={"target": "spread:3", "attempt": "1"})
        made = _open(provider.generate(request, _context(request)).image)
        assert made.size == sizes[name] and len(_plates(made)) == 2


#: Wat de schilder vóór ronde 5a maakte (gemeten op de code van 6acd0ba): de maat, de sha256 van alle beeldpunten en het
#: grove beeld van 4 bij 2 vakjes. ``letters`` enzovoort: hetzelfde beeld met dat defect.
BEFORE = {
    "zonder defect": ((1344, 756), "f8d5ffa74b6619e3323086080fbff2f215a69f7e061ab94a74cd3c0777e9cf6b",
                      "faf5e6e0f2e4b1d6d6afe1d6faf5e6d6ebe187abb67f8dba"),
    "busy_text_zone": ((1344, 756), "5aca0992b1dc3f41fa9532d9bab4c18f0bf00d51048e5a94d3d56cbd3fd24707",
                       "a09485abbaacb1d6d6afe1d69c9082abbdb387abb67f8dba"),
    "low_contrast": ((1344, 756), "57fab41202782efa5e0ad5de9c474e1b1bcf56cb591bfdaf3113523e03ba5ad3",
                     "645240838d7db1d6d6afe1d664524079867a87abb67f8dba"),
    "letters": ((1344, 756), "dea5e9b5321a2f40e1fde77c41ab0583b9faef73c9ef646036feee2fa6eb8610",
                "faf5e6dff1e2add0d0afe1d6faf5e6d6ebe187abb67f8dba"),
    "referentie": ((1024, 1024), "3c31d9ce10de273badc56b4cabaf04ae106ef64d56ec7fa379d792484a6dc819",
                   "aeece1aeece1aceaddb7dccb92d7da8fc1cc879dac7e91a5"),
    "master": ((1376, 768), "702fd52246cea93d1acf712b4dfd62c8c856bd690462913bb9895ab3e84a2b8f",
               "faf5e6f5dbe7d9afd5ecb0e8faf5e6e3d1c8b78783c5a0a7"),
    "via de mock": ((1344, 756), "03629d31d4fca97273e6c62f4f6301850f27e7f860d70e10fe8585000b7de5bf",
                    "faf5e6e1f3d8b9eec1afd9c2faf5e6cfe0cf7aacab84a4b0"),
    "via de mock, wrong_aspect": ((1152, 864), "a7f4a502efa43a567fa548369415760b80702e4a4d44e657699ff65b30520583",
                                  "faf5e6e1f3d8b9eec1b0d6c2faf5e6cfe0cf7bacab86a5b1"),
    "via de mock, low_resolution": ((1360, 765), "66d05441c7302217f5d456afce34303405409e829238188a7302e176cde50e7d",
                                    "faf5e6e1f3d8b9eec1afd8c1faf5e6cfe0cf7aacab84a4b0"),
    "via de mock, busy_text_zone": ((1344, 756), "57af477ee472a87864d4ef5a43e33fcd22a24ce0a418ff4def5ef381e1fc970a",
                                    "a4998ab4c2a7b9eec1afd9c2a19586a0af9d7aacab84a4b0"),
    "via de mock, low_contrast": ((1344, 756), "0f8983f07ee6bec205f4d470ebf1db2f9631db9abc828ea03343c9772aee2e97",
                                  "645240848d71b9eec1afd9c2645240727b687aacab84a4b0"),
    "via de mock, letters": ((1344, 756), "92596e36de85c618cf42a471f7b77bea79a532a230cb17ca766045ac1a3d02c4",
                             "faf5e6e0f1d7b5e7bbafd9c2faf5e6cfe0cf7aacab84a4b0"),
}


def _made_without_a_base(name: str) -> bytes:
    if name.startswith("via de mock"):
        kind = name.partition(", ")[2]
        request = _request("1K")
        faults = FaultScript([Fault(kind, "*")]) if kind else None
        return MockImageProvider(faults=faults).generate(request, _context(request)).image
    if name == "referentie":
        return paint(PaintSpec(1024, 1024, seed="vast#2", label="ref CHILD-MAIN", ivory_zone=None))
    if name == "master":
        return paint(PaintSpec(1376, 768, seed="vast#3", label="MOCK-VIS-S01", mark=MOCK_MASTER_MARK))
    return paint(PaintSpec(1344, 756, seed="vast#1", label="spread 3", defect="" if name == "zonder defect" else name))


@pytest.mark.parametrize("name", list(BEFORE))
def test_pictures_without_a_base_are_unchanged(name: str) -> None:
    """Een beeld zonder vaste plaat is in ronde 5a geen beeldpunt veranderd.

    De precieze controle geldt voor de Pillow-versie waarmee is gemeten: een andere versie tekent de letters van het
    opschrift soms een haar anders. Het grove beeld moet met elke versie kloppen (hooguit één stap verschil per kleur).
    """
    size, digest, coarse = BEFORE[name]
    image = _open(_made_without_a_base(name))
    assert image.size == size
    if PIL.__version__ == "13.0.0":
        assert hashlib.sha256(image.tobytes()).hexdigest() == digest
    found = np.asarray(image.resize((4, 2), Image.Resampling.BOX)).astype(int)
    assert np.abs(found - np.frombuffer(bytes.fromhex(coarse), dtype=np.uint8).reshape(2, 4, 3).astype(int)).max() <= 1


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
    # V2-BEELD (ronde 5a): over de rand van een masker schilderen kan alleen als er een vaste plaat met een masker is.
    # Dat defect heeft zijn eigen test (test_paint_on_base_defects); zonder vaste plaat weigert de schilder het.
    with pytest.raises(ValueError, match="alleen op een vaste plaat"):
        paint(PaintSpec(*size, seed=SEED, label="spread 3", defect="paint_outside_mask"))
    images = {defect: _open(paint(PaintSpec(*size, seed=SEED, label="spread 3", defect=defect)))
              for defect in DEFECTS if defect != "paint_outside_mask"}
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


# ---------------------------------------------------------------------------------------------------------------
# Schilderen op een vaste plaat met een masker (pakket V2-BEELD, ontwerp §17.6)
# ---------------------------------------------------------------------------------------------------------------

BASE_SIZE = (1152, 576)
#: De vouw van de dubbele pagina en de rand waar het opschrift niet mag staan (delen van de breedte en de hoogte).
FOLD, EDGE = (0.46, 0.54), 0.03


def _file(picture: Image.Image, format: str = "PNG") -> bytes:
    buffer = io.BytesIO()
    picture.save(buffer, format=format)
    return buffer.getvalue()


def _room(size=BASE_SIZE) -> bytes:
    """Een getekende vaste plaat zonder zuiver wit: links effen papier, rechts een verloop."""
    picture = Image.composite(Image.new("RGB", size, (190, 170, 150)), Image.new("RGB", size, (150, 160, 140)),
                              Image.linear_gradient("L").resize(size))
    picture.paste((253, 235, 212), (0, 0, round(0.3 * size[0]) + 1, size[1]))
    return _file(picture)


def _shape(*boxes, size=BASE_SIZE) -> bytes:
    """Een hard masker: wit in elk vlak (delen van de plaat), verder zwart."""
    picture = Image.new("L", size, 0)
    for left, top, right, bottom in boxes:
        ImageDraw.Draw(picture).rectangle((round(left * size[0]), round(top * size[1]), round(right * size[0]) - 1,
                                           round(bottom * size[1]) - 1), fill=255)
    return _file(picture)


def _spec(size=BASE_SIZE, *, defect="", seed=SEED, label="spread 3") -> PaintSpec:
    return PaintSpec(*size, seed=seed, label=label, ivory_zone=QUIET_ZONE_V2, defect=defect)


def _numbers(data: bytes) -> np.ndarray:
    return np.asarray(_open(data)).astype(int)


#: Vlakken zoals ze in de standaard voorkomen: één breed vlak, een smal kindvlak, twee losse vlakken en een lage strook.
SHAPES = {
    "breed": [(0.31, 0.10, 0.95, 0.93)],
    "smal": [(0.75, 0.28, 0.92, 0.93)],
    "twee vlakken": [(0.31, 0.30, 0.45, 0.93), (0.62, 0.20, 0.90, 0.90)],
    "lage strook": [(0.32, 0.62, 0.95, 0.93)],
    "over de vouw": [(0.36, 0.20, 0.62, 0.93)],
}


@pytest.mark.parametrize("shape", list(SHAPES))
def test_mark_on_a_base_stays_readable_inside_the_mask(shape: str) -> None:
    """Alles buiten het masker wordt later teruggeplakt, dus het woord MOCK moet in het witte deel staan: leesbaar,
    buiten de vouw en weg van de rand."""
    mask = _shape(*SHAPES[shape])
    white = _numbers(mask) == 255
    width, height = BASE_SIZE
    for number in range(2):
        for defect in DEFECTS:
            made = paint_on_base(_room(), mask, _spec(defect=defect, seed=f"{shape}#{number}"))
            picture = _numbers(made)
            sign = (picture == 255).all(axis=2)  # zuiver wit staat alleen op het bordje
            rows, columns = np.where(sign)
            left, right, top, bottom = columns.min(), columns.max(), rows.min(), rows.max()
            assert white[top:bottom + 1, left:right + 1].all(), (shape, number, defect)
            assert right < FOLD[0] * width or left > FOLD[1] * width, (shape, number, defect)
            assert left >= EDGE * width and right < (1 - EDGE) * width
            assert top >= EDGE * height and bottom < (1 - EDGE) * height
            # er staan letters op, niet kleiner dan tien beeldpunten: donker op wit
            dark = (picture[top:bottom + 1, left:right + 1] < 60).all(axis=2)
            assert dark.sum() > 150 and bottom - top >= 2 * 10, (shape, number, defect)
            info = _open(made).info
            assert (info["mock"], info["mock-mark"], info["mock-label"]) == ("1", MOCK_MARK, "spread 3")
            assert info["mock-seed"] == f"{shape}#{number}" and info.get("mock-defect", "") == defect
            assert info["srgb"] == 0


def test_paint_on_base_is_deterministic(tmp_path: Path) -> None:
    base, mask = _room(), _shape(*SHAPES["breed"])
    first = paint_on_base(base, mask, _spec())
    assert paint_on_base(bytearray(base), bytearray(mask), _spec()) == first
    other = _numbers(paint_on_base(base, mask, _spec(seed="iets anders")))
    assert (other != _numbers(first)).any(axis=2).mean() > 0.2
    code = (
        "import hashlib, io, sys; from kinderboek.services.painter import PaintSpec, paint_on_base, QUIET_ZONE_V2\n"
        "base, mask = (open(path, 'rb').read() for path in sys.argv[1:3])\n"
        f"spec = PaintSpec(1152, 576, seed={SEED!r}, label='spread 3', ivory_zone=QUIET_ZONE_V2)\n"
        "print(hashlib.sha256(paint_on_base(base, mask, spec)).hexdigest())"
    )
    paths = [tmp_path / "basis.png", tmp_path / "masker.png"]
    for path, data in zip(paths, (base, mask), strict=True):
        path.write_bytes(data)
    source_root = str(Path(painter.__file__).resolve().parents[2])
    result = subprocess.run([sys.executable, "-c", code, *map(str, paths)], capture_output=True, text=True, check=True,
                            timeout=120, env={**os.environ, "PYTHONHASHSEED": "4321", "PYTHONPATH": source_root})
    assert result.stdout.strip() == hashlib.sha256(first).hexdigest()


def test_paint_on_base_defects() -> None:
    """Elk defect op zijn eigen plek: het tekstvlak buiten het masker, de letters erin, een figuur over de rand."""
    base, mask = _room(), _shape(*SHAPES["twee vlakken"])
    white, ground = _numbers(mask) == 255, _numbers(base)
    made = {defect: _numbers(paint_on_base(base, mask, _spec(defect=defect))) for defect in DEFECTS}
    changed = {defect: np.abs(picture - ground).max(axis=2) > 24 for defect, picture in made.items()}
    outside = {defect: marks[~white].mean() for defect, marks in changed.items()}
    quiet = np.zeros_like(white)
    quiet[:, : math.floor(QUIET_ZONE_V2[2] * BASE_SIZE[0])] = True

    assert 0.02 < outside[""] < 0.045 and 0.02 < outside["letters"] < 0.045
    # het rustige vlak links ligt buiten het masker: daar zit het defect, en verder is er buiten niets bijzonders
    assert changed["low_contrast"][quiet].mean() > 0.99 and changed["busy_text_zone"][quiet].mean() > 0.35
    text = relative_luminance(TEXT_COLOR)
    region = (0.06, 0.15, 0.29, 0.85)
    pictures = {name: Image.fromarray(made[name].astype(np.uint8)) for name in ("", "low_contrast", "busy_text_zone")}
    assert contrast_ratio(text, region_tone(pictures[""], region).luminance) >= 7
    assert contrast_ratio(text, region_tone(pictures["low_contrast"], region).luminance) < 2
    assert region_tone(pictures["busy_text_zone"], region).variation >= 15 > region_tone(pictures[""], region).variation
    for defect in ("busy_text_zone", "low_contrast"):
        assert changed[defect][~white & ~quiet].mean() < 0.045
    # letters: alleen in het witte deel is er iets bijgekomen
    extra = (made["letters"] != made[""]).any(axis=2)
    assert extra.any() and not extra[~white].any()
    # over de rand: een figuur dat aan beide kanten van de rand van het vlak staat
    assert outside["paint_outside_mask"] > 0.08
    figure = changed["paint_outside_mask"] & ~changed[""]
    assert (figure & white).any() and (figure & ~white).sum() > 5_000


def test_paint_on_base_spoils_the_quiet_zone_only_outside_the_mask() -> None:
    """Loopt een masker toch het rustige vlak in, dan blijft wat daar geschilderd is staan."""
    base, mask = _room(), _shape((0.15, 0.10, 0.95, 0.93))
    inside = _numbers(mask) == 255
    plain, spoiled = (_numbers(paint_on_base(base, mask, _spec(defect=defect))) for defect in ("", "low_contrast"))
    assert np.array_equal(plain[inside], spoiled[inside])
    assert (np.abs(plain - spoiled).max(axis=2)[:, :100] > 24).mean() > 0.95  # links van het masker is het wel bedorven


def test_the_label_is_written_on_the_painted_base() -> None:
    """Op het bordje staat ook voor welke plaat dit proefbeeld is."""
    base, mask = _room(), _shape(*SHAPES["breed"])
    three, eight = (_numbers(paint_on_base(base, mask, _spec(label=label))) for label in ("spread 3", "spread 8"))
    rows, columns = np.where((three != eight).any(axis=2))
    assert 0 < rows.max() - rows.min() < 20 and 0 < columns.max() - columns.min() < 20  # precies één cijfer verschilt


def test_paint_on_base_refuses_what_cannot_be_painted() -> None:
    base, mask, spec = _room(), _shape(*SHAPES["breed"]), _spec()
    grey = _open(mask)
    whole = _shape((0.0, 0.0, 1.0, 1.0))
    for arguments, message in (
        ((b"", mask, spec), "De vaste plaat moet uit bytes bestaan"),
        ((b"geen beeld", mask, spec), "De vaste plaat is niet te lezen"),
        ((base[:3000], mask, spec), "De vaste plaat is niet te lezen"),
        ((_file(_open(base), "BMP"), mask, spec), "De vaste plaat is niet te lezen.*geen PNG, JPEG of WebP"),
        ((base, None, spec), "Het masker moet uit bytes bestaan"),
        ((base, b"geen beeld", spec), "Het masker is niet te lezen"),
        ((base, _file(grey.convert("RGB")), spec), "gewone grijstinten"),
        ((base, _shape(*SHAPES["breed"], size=(1150, 575)), spec), "niet even groot"),
        ((base, _file(Image.new("L", BASE_SIZE, 0)), spec), "geen wit deel"),
        ((base, _file(Image.new("L", BASE_SIZE, 254)), spec), "geen wit deel"),  # bijna wit is niet helemaal vrij
        ((base, _shape((0.5, 0.5, 0.55, 0.55)), spec), "geen plek over voor het opschrift MOCK"),
        ((base, _shape((0.47, 0.1, 0.53, 0.9)), spec), "geen plek over voor het opschrift MOCK"),  # alleen de vouw
        # wel plek voor een heel klein opschrift, maar niet voor een leesbaar: minstens 10 beeldpunten, en 1,8 % van de hoogte
        ((base, _shape((0.60, 0.40, 0.68, 0.48)), spec), "geen plek over voor het opschrift MOCK"),
        ((_room((640, 320)), _shape((0.60, 0.40, 0.76, 0.48), size=(640, 320)), _spec((640, 320))), "geen plek over"),
        ((_room((2048, 1024)), _shape((0.60, 0.40, 0.70, 0.45), size=(2048, 1024)), _spec((2048, 1024))), "geen plek over"),
        ((base, whole, _spec(defect="paint_outside_mask")), "het masker laat geen rand over"),
        ((base, whole, _spec(defect="low_contrast")), "het rustige vlak ligt helemaal in het masker"),
        ((base, whole, _spec(defect="busy_text_zone")), "het rustige vlak ligt helemaal in het masker"),
    ):
        with pytest.raises(ValueError, match=message):
            paint_on_base(*arguments)
    with pytest.raises(TypeError, match="PaintSpec"):
        paint_on_base(base, mask, {"width": 1152})
    # een masker over de hele plaat mag wel: dan schildert het model overal
    assert len(paint_on_base(base, whole, spec)) > 1000


def test_paint_on_base_gives_its_own_size() -> None:
    base, mask = _room((640, 320)), _shape(*SHAPES["breed"], size=(640, 320))
    for size in (BASE_SIZE, (1344, 756), (2048, 1024)):
        made = _open(paint_on_base(base, mask, _spec(size)))
        assert (made.format, made.mode, made.size) == ("PNG", "RGB", size)
