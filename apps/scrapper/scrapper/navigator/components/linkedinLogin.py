from commonlib.exceptionUtil import try_or_warn
from commonlib.observability import get_logger
from commonlib.terminalColor import yellow
from ...services.selenium.browser_service import sleep

logger = get_logger("scrapper.linkedinLogin")

CSS_SEL_LOGIN_USER = 'input[type=email]'
CSS_SEL_LOGIN_PWD = 'input[type=password]'
CSS_SEL_LOGIN_BUTTON = 'button[type=button]'  # login form is rendered twice, the submit is the last button of the last copy
CSS_SEL_LOGIN_BUTTON_LEGACY = 'button[type=submit]'
# "keep me signed in" moved from an ARIA toggle to a native checkbox; classes/ids are hashed and aria-label is localized
CSS_SEL_LOGIN_REMEMBER_ME = ', '.join([
    'div[role=checkbox][aria-checked="true"]',
    'input[type=checkbox][checked]',
])
REMEMBER_ME_LABEL_HINTS = ('remember', 'signed in', 'keep me', 'mantener', 'recordar', 'sesion')


class LinkedinLogin:
    """Fills and submits the LinkedIn login form, and clears its "remember me" toggle."""

    def __init__(self, selenium):
        self.selenium = selenium

    def login(self, user_email, user_pwd):
        self.selenium.loadPage('https://www.linkedin.com/login')
        self.selenium.waitUntilPageIsLoaded(30)
        if self.selenium.getUrl().find('linkedin.com/feed/') > -1:
            return
        sleep(1, 1)
        self.selenium.waitUntil_presenceLocatedElement(CSS_SEL_LOGIN_USER)
        self.selenium.waitUntil_presenceLocatedElement(CSS_SEL_LOGIN_PWD)
        user_elms = self.selenium.getElms(CSS_SEL_LOGIN_USER)
        pwd_elms = self.selenium.getElms(CSS_SEL_LOGIN_PWD)
        if not user_elms or not pwd_elms:
            raise Exception('Login form elements not found')
        self.selenium.sendKeys(user_elms.pop(), user_email)
        self.selenium.sendKeys(pwd_elms.pop(), user_pwd)
        self.uncheck_remember_me()
        self.loginSubmit()

    def uncheck_remember_me(self):
        elms = self.selenium.getElms(CSS_SEL_LOGIN_REMEMBER_ME)
        if not elms:
            elms = self._find_remember_me_by_label()
        if not elms:
            logger.info("linkedin.login.remember_me_absent", console=yellow('"Remember me" checkbox not found or already unchecked'))
            return
        for elm in elms:
            try_or_warn(lambda e=elm: self.selenium.checkboxUnselect(e), 'Could not uncheck "remember me" checkbox')

    def _find_remember_me_by_label(self):
        for elm in self.selenium.getElms('input[type=checkbox], div[role=checkbox]'):
            label = ' '.join(filter(None, [
                self.selenium.getAttr(elm, 'aria-label'),
                self.selenium.getAttr(elm, 'aria-labelledby'),
                self.selenium.getAttr(elm, 'name'),
                self.selenium.getAttr(elm, 'id'),
            ])).lower()
            if any(hint in label for hint in REMEMBER_ME_LABEL_HINTS):
                return [elm]
        return []

    def loginSubmit(self):
        """LinkedIn used to submit with button[type=submit], nowadays the whole form is a JS widget whose last button submits"""
        for cssSel in (CSS_SEL_LOGIN_BUTTON_LEGACY, CSS_SEL_LOGIN_BUTTON):
            elms = self.selenium.getElms(cssSel)
            if elms:
                self.selenium.waitAndClick(elms.pop())
                return
        raise Exception('Login submit button not found')
