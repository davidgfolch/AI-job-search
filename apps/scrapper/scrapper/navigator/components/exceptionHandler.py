from commonlib.decorator.retry import retry, StackTrace
from commonlib.observability import get_logger
from commonlib.terminalColor import yellow

logger = get_logger("scrapper.exceptionHandler")

CSS_SEL_PASSCODE_ERROR = "#label-passcode-input-error"
CSS_SEL_CLOUDFLARE = 'iframe[src*="challenges.cloudflare"], .cf-turnstile, #challenge-running, #cf-challenge-running'


@retry(retries=60, delay=1, raiseException=False, stackTrace=StackTrace.NEVER)
def wait_for_cloudflare_filter(selenium, email_css_selector):
    if selenium.waitUntil_presenceLocatedElement_noError(email_css_selector) or \
        selenium.waitUntil_presenceLocatedElement_noError('#AccountMenu'):
        return
    raise Exception("Could not login because cloudFlare security filter was not resolved")


@retry(retries=60, delay=2, raiseException=False, stackTrace=StackTrace.NEVER)
def wait_for_cloudflare_challenge(selenium):
    title = str(selenium.getTitle() or '').lower()
    if selenium.getElms(CSS_SEL_CLOUDFLARE) or 'just a moment' in title:
        logger.warning("cloudflare.challenge_detected", console=yellow('SOLVE A CLOUDFLARE FILTER in selenium webbrowser...'))
        raise Exception("Cloudflare challenge detected")


def check_for_otp_error(selenium, error_css_selector=CSS_SEL_PASSCODE_ERROR):
    inputError = selenium.getElms(error_css_selector)
    if len(inputError) > 0 and inputError[0].is_displayed():
        return True
    return False


def raise_if_otp_invalid(selenium, error_css_selector=CSS_SEL_PASSCODE_ERROR, error_message="Invalid OTP code"):
    if check_for_otp_error(selenium, error_css_selector):
        raise ValueError(error_message)


def wait_for_element_present(selenium, css_selector, timeout=10):
    return selenium.waitUntil_presenceLocatedElement_noError(css_selector, timeout=timeout)


def is_element_present(selenium, css_selector):
    return selenium.waitUntil_presenceLocatedElement_noError(css_selector, timeout=3)
