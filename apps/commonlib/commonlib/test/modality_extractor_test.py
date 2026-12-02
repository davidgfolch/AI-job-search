import pytest

from commonlib.modality_extractor import extract_modalities, modalities_to_db, normalize_modalities


@pytest.mark.parametrize(
    "title,location,markdown,expected",
    [
        ("Java dev", "Remote", "", ["REMOTE"]),
        ("Java dev", "Hybrid", "", ["HYBRID"]),
        ("Java dev", "On site", "", ["ON_SITE"]),
        ("Java dev", "", "", []),
        ("Title", "", "Modalidad de trabajo: presencial", ["ON_SITE"]),
        ("Title", "", "Modalidad: remoto o híbrido", ["REMOTE", "HYBRID"]),
        ("Title", "", "Flexible: either remote or on-site", ["REMOTE", "ON_SITE"]),
        ("Title", "", "Teletrabajo, presencial o mixto", ["REMOTE", "HYBRID", "ON_SITE"]),
        ("Analista 100% remota", "", "", ["REMOTE"]),
        ("Analista 100 % remota", "", "", ["REMOTE"]),
        ("Title", "", "Modalidad: 100% remota", ["REMOTE"]),
        ("Dev", "", "Jornada remota con visitas puntuales", ["REMOTE"]),
        ("Dev", "", "Puesto totalmente remota", ["REMOTE"]),
        ("Dev", "", "La jornada es remota", ["REMOTE"]),
        ("Title", "", "Modalidad híbrida con horario flexible", ["HYBRID"]),
        ("Title", "", "Modalidad: híbrida", ["HYBRID"]),
        ("Analista Programador/a java (modalidad hibrida)", "", "", ["HYBRID"]),
        ("Dev", "", "Modalidad de trabajo híbrida con oficina en Oviedo", ["HYBRID"]),
        ("Dev", "", "La posición es híbrida", ["HYBRID"]),
    ],
)
def test_extract_modalities(title, location, markdown, expected):
    assert extract_modalities(title, location, markdown) == expected


def test_multiple_cues_are_all_kept_and_ordered():
    assert extract_modalities("Hybrid role", "", "You can also work remotely") == ["REMOTE", "HYBRID"]


def test_feminine_remote_needs_a_work_context():
    assert extract_modalities("Especialista Operaci\u00f3n Remota desde Centro de Control", "", "") == []
    assert extract_modalities("Product Software Engineer", "", "Soporte al equipo comercial de forma remota y local.") == []


def test_feminine_hybrid_needs_a_work_context():
    assert extract_modalities("Ingeniero de datos", "", "Somos una compa\u00f1\u00eda pionera en la hibridaci\u00f3n de la Inteligencia Artificial.") == []
    assert extract_modalities("T\u00e9cnico de flota", "", "Gestionamos la flota h\u00edbrida m\u00e1s moderna del mercado.") == []
    assert extract_modalities("Arquitecto IoT", "", "Dise\u00f1ar arquitecturas IoT h\u00edbridas (edge/cloud).") == []


def test_semipresencial_is_not_reported_as_on_site():
    assert extract_modalities("Dev", "", "Jornada semipresencial") == ["HYBRID"]


def test_explicit_modalidad_wins_over_the_whole_description():
    markdown = "Modalidad: presencial\n\nEl resto del equipo trabaja en remoto."
    assert extract_modalities("Dev", "", markdown) == ["ON_SITE"]


@pytest.mark.parametrize(
    "title,markdown,expected",
    [
        ("Backend Engineer (100% Remoto)", "Modelo híbrido: 2 días en oficina", ["REMOTE"]),
        ("Full Remote Senior Java", "Trabajo presencial ocasional en Madrid", ["REMOTE"]),
        ("Híbrido (teletrabajo posible)", "", ["REMOTE", "HYBRID"]),
        ("Dev", "Trabajo híbrido con opción en remoto", ["REMOTE", "HYBRID"]),
        ("100% remoto", "Modalidad: presencial", ["ON_SITE"]),
        ("Backend 100% remota", "Modelo híbrido: 2 días en oficina", ["REMOTE"]),
    ],
)
def test_remote_title_wins_over_description_cues(title, markdown, expected):
    assert extract_modalities(title, "", markdown) == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, []),
        ("", []),
        ("REMOTE", ["REMOTE"]),
        ("REMOTE,HYBRID", ["REMOTE", "HYBRID"]),
        ("ON_SITE,HYBRID,REMOTE", ["REMOTE", "HYBRID", "ON_SITE"]),
        (["hybrid", " remote ", "hybrid"], ["REMOTE", "HYBRID"]),
        (("ON_SITE",), ["ON_SITE"]),
        ("remote,bogus", ["REMOTE"]),
        (["REMOTE,HYBRID"], ["REMOTE", "HYBRID"]),
        (42, []),
    ],
)
def test_normalize_modalities(value, expected):
    assert normalize_modalities(value) == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, None),
        ([], None),
        (["REMOTE"], "REMOTE"),
        ("HYBRID,REMOTE", "REMOTE,HYBRID"),
        (["REMOTE", "HYBRID", "ON_SITE"], "REMOTE,HYBRID,ON_SITE"),
        (["bogus"], None),
    ],
)
def test_modalities_to_db(value, expected):
    assert modalities_to_db(value) == expected


@pytest.mark.parametrize("markdown,expected", [
    ("Híbrido, Jornada completa\n\nAcerca del empleo\n\n2 días en oficina y 3 días de teletrabajo.", ["HYBRID"]),
    ("Presencial, Jornada completa\n\nAcerca del empleo\n\nTrabajo en remoto ocasional.", ["ON_SITE"]),
    ("47K €/yr - 55K €/yr, En remoto, Jornada completa\n\nModelo híbrido.", ["REMOTE"]),
    ("En remoto, Jornada completa\n\nBackend in Java.", ["REMOTE"]),
])
def test_offer_summary_line_wins_over_the_description(markdown, expected):
    assert extract_modalities("AI Engineer", "", markdown) == expected


def test_summary_line_beats_a_remote_title():
    assert extract_modalities("Backend 100% remoto", "", "En remoto, Jornada completa\n\nBackend in Java.") == ["REMOTE"]


def test_hybrid_split_description_is_one_arrangement():
    markdown = "El modelo híbrido combina 4 días en oficina y 1 día de teletrabajo."
    assert extract_modalities("AI Engineer", "", markdown) == ["HYBRID"]


def test_hybrid_description_does_not_add_the_remote_side():
    markdown = "Somos un equipo distribuido.\nEl modelo híbrido combina 4 días en oficina y 1 día de teletrabajo.\nAñadimos valor con la IA."
    assert extract_modalities("AI Engineer", "", markdown) == ["HYBRID"]


def test_hybrid_with_an_option_keeps_both_modalities():
    assert extract_modalities("Dev", "", "Trabajo híbrido con opción en remoto") == ["REMOTE", "HYBRID"]
