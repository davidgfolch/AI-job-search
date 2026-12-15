from unittest.mock import MagicMock, patch

import pytest
from scrapper.navigator.components.linkedinLogin import CSS_SEL_LOGIN_PWD, CSS_SEL_LOGIN_USER, LinkedinLogin
from scrapper.navigator.test.linkedinNavigator_data import LOGIN_SUBMIT_CASES


@pytest.fixture
def mock_selenium():
    return MagicMock()


@pytest.fixture
def login(mock_selenium):
    return LinkedinLogin(mock_selenium)


def test_login_already_logged_in(login, mock_selenium):
    mock_selenium.getUrl.return_value = 'https://www.linkedin.com/feed/'
    login.login("user", "pass")
    mock_selenium.sendKeys.assert_not_called()


@patch('scrapper.navigator.components.linkedinLogin.sleep')
@pytest.mark.parametrize("remember_me, checkbox_raises_error", [(True, False), (True, True), (False, False)])
def test_login(mock_sleep, login, mock_selenium, remember_me, checkbox_raises_error):
    mock_selenium.getUrl.return_value = 'https://www.linkedin.com/login'
    if checkbox_raises_error:
        mock_selenium.checkboxUnselect.side_effect = Exception("error")
    user_elm, pwd_elm, remember_elm, submit_elm = MagicMock(), MagicMock(), MagicMock(), MagicMock()
    # getElms: user, pwd, remember selector, [label fallback only when selector empty], loginSubmit legacy, loginSubmit button
    side_effect = [[user_elm], [pwd_elm], [remember_elm] if remember_me else []]
    if not remember_me:
        side_effect.append([])  # label fallback
    side_effect += [[], [submit_elm]]
    mock_selenium.getElms.side_effect = side_effect
    login.login("user", "pass")
    mock_selenium.waitUntil_presenceLocatedElement.assert_any_call(CSS_SEL_LOGIN_USER)
    mock_selenium.waitUntil_presenceLocatedElement.assert_any_call(CSS_SEL_LOGIN_PWD)
    assert mock_selenium.waitUntil_presenceLocatedElement.call_count == 2
    mock_selenium.sendKeys.assert_any_call(user_elm, 'user')
    mock_selenium.sendKeys.assert_any_call(pwd_elm, 'pass')
    if remember_me:  # a failing uncheck is warned about but must not abort the login
        mock_selenium.checkboxUnselect.assert_called_with(remember_elm)
    else:  # no toggle on the page, or already unchecked
        mock_selenium.checkboxUnselect.assert_not_called()
    mock_selenium.waitAndClick.assert_called_once_with(submit_elm)


@pytest.mark.parametrize("legacy_elms, button_elms, clicked_from", LOGIN_SUBMIT_CASES)
def test_loginSubmit(login, mock_selenium, legacy_elms, button_elms, clicked_from):
    expected_elm = (legacy_elms or button_elms)[-1]
    mock_selenium.getElms.side_effect = [list(legacy_elms), list(button_elms)]  # loginSubmit pops from the returned list
    login.loginSubmit()
    mock_selenium.getElms.assert_called_with(clicked_from)  # resolution stops on the first selector that matches
    mock_selenium.waitAndClick.assert_called_once_with(expected_elm)


def test_loginSubmit_not_found(login, mock_selenium):
    mock_selenium.getElms.return_value = []
    with pytest.raises(Exception, match='Login submit button not found'):
        login.loginSubmit()
    mock_selenium.waitAndClick.assert_not_called()


@pytest.mark.parametrize("label, expected", [
    ('Mantener sesión iniciada', True),
    ('Remember me', True),
    ('Keep me signed in', True),
    ('Something else', False),
])
def test_uncheck_remember_me_label_fallback(login, mock_selenium, label, expected):
    checkbox = MagicMock()
    mock_selenium.getElms.side_effect = [[], [checkbox]]  # selector miss, then checkbox scan
    mock_selenium.getAttr.side_effect = lambda elm, attr: label if attr == 'aria-label' else ''
    login.uncheck_remember_me()
    if expected:
        mock_selenium.checkboxUnselect.assert_called_once_with(checkbox)
    else:
        mock_selenium.checkboxUnselect.assert_not_called()


def test_uncheck_remember_me_native_checked(login, mock_selenium):
    checkbox = MagicMock()
    mock_selenium.getElms.return_value = [checkbox]
    login.uncheck_remember_me()
    mock_selenium.checkboxUnselect.assert_called_once_with(checkbox)
