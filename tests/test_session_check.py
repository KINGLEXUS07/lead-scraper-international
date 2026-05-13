from src.session_check import detect_session_state


def test_detect_instagram_logged_in_text():
    text = "Accueil Rechercher Explorer Reels Messages Notifications Créer Profil"

    state = detect_session_state("instagram", "https://www.instagram.com/", text)

    assert state == "logged_in"


def test_detect_instagram_probable_logged_in_from_core_nav_text():
    text = "Messages Notifications"

    state = detect_session_state("instagram", "https://www.instagram.com/", text)

    assert state == "logged_in"


def test_detect_instagram_login_required_text():
    text = "Connectez-vous pour voir les photos et vidéos de vos amis."

    state = detect_session_state("instagram", "https://www.instagram.com/accounts/login/", text)

    assert state == "login_required"


def test_detect_facebook_logged_in_text():
    text = "Accueil Amis Marketplace Groupes Menu Notifications"

    state = detect_session_state("facebook", "https://www.facebook.com/", text)

    assert state == "logged_in"


def test_detect_facebook_logged_in_without_friends_marker():
    text = "Accueil Marketplace Groupes Notifications Menu Fil Story"

    state = detect_session_state("facebook", "https://www.facebook.com/", text)

    assert state == "logged_in"


def test_detect_blocked_or_checkpoint_text():
    text = "Nous devons vérifier votre identité avant de continuer."

    state = detect_session_state("facebook", "https://www.facebook.com/checkpoint/", text)

    assert state == "blocked"


def test_detect_instagram_challenge_as_blocked():
    text = "Challenge required Notifications Messages"

    state = detect_session_state("instagram", "https://www.instagram.com/challenge/", text)

    assert state == "blocked"
