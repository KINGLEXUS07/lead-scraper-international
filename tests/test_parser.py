from src.parser import classify_domain, extract_location, extract_phone, extract_whatsapp, parse_followers


def test_extract_whatsapp_from_wa_me_ci_number():
    text = "Contact rapide: wa.me/2250708091011 - Boutique mode Yopougon"

    assert extract_whatsapp(text) == "+2250708091011"


def test_extract_whatsapp_from_formatted_ci_number():
    text = "Salon de coiffure Cocody WhatsApp: +225 07 08 09 10 11"

    assert extract_whatsapp(text) == "+2250708091011"


def test_extract_phone_from_international_number():
    text = "Contact: 01 42 68 53 00, Paris"

    assert extract_phone(text, default_country="FR") == "+33142685300"


def test_extract_whatsapp_from_international_text_without_ci_default():
    text = "WhatsApp: 514 555 0199 Montreal"

    assert extract_whatsapp(text, default_country="CA") == "+15145550199"


def test_parse_followers_with_k_suffix():
    assert parse_followers("1.2K abonnés") == 1200


def test_parse_followers_with_french_decimal_comma():
    assert parse_followers("5,3k followers") == 5300


def test_parse_followers_with_plain_number_requires_followers_marker():
    assert parse_followers("850 abonnés") == 850


def test_parse_followers_ignores_unrelated_plain_number():
    assert parse_followers("2 photos publiées cette semaine") is None


def test_parse_followers_ignores_minutes_as_million_suffix():
    assert parse_followers("22 min · publication récente") is None


def test_parse_followers_suffix_requires_social_marker():
    assert parse_followers("22 M vues") is None
    assert parse_followers("22 K followers") == 22000


def test_classify_domain_from_business_bio():
    assert classify_domain("Salon coiffure, tresses, perruques à Abidjan") == "beaute"


def test_extract_location_ci_city():
    assert extract_location("Restaurant africain situé à Cocody Riviera") == "Cocody"
