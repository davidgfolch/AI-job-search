from selenium.common.exceptions import ElementClickInterceptedException, ElementNotInteractableException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from commonlib.decorator.retry import retry, StackTrace
from commonlib.observability import get_logger
from commonlib.terminalColor import green, yellow, printHR
from ..core import baseScrapper
from ..services.selenium.browser_service import sleep
import re

from .baseNavigator import BaseNavigator
from .components.indeedAuthenticator import IndeedAuthenticator

logger = get_logger("scrapper.indeedNavigator")

CSS_SEL_SEARCH_RESULT_ITEMS_FOUND = ".jobsearch-JobCountAndSortPane-jobCount > span:nth-child(1)"
CSS_SEL_GLOBAL_ALERT_HIDE = "div.ij-SearchListingPageContent-heading h1"
CSS_SEL_JOB_MODAL_CLOSE_BTN='div[aria-modal="true"] button[aria-label="cerrar"]'

# SEARCH
CSS_SEL_SEARCH_WHAT = "#text-input-what"
CSS_SEL_SEARCH_WHERE = "#text-input-where"
CSS_SEL_SEARCH_BTN = ".yosegi-InlineWhatWhere-primaryButton"
CSS_SEL_JOB_COUNT = ".jobsearch-JobCountAndSortPane-jobCount"
CSS_SEL_SORT_BY_DATE = "a[aria-labelledby='sortByLabel fechaLabel']"

# LIST
CSS_SEL_JOB_CARD = ".job_seen_beacon, .job_card, .jobsearch-SerpJobCard"
CSS_SEL_JOB_LI = ".job_seen_beacon"
CSS_SEL_JOB_LINK = ".jobTitle a, .jobTitle > a, h2.jobTitle > a, td.resultContent > div > h2 > a"
CSS_SEL_NEXT_PAGE_BUTTON = 'a[data-testid="pagination-page-next"]'
CSS_SEL_PAGINATION = ".css-1i78dwh, .pagination"

# JOB DETAIL
CSS_SEL_JOB_TITLE = ["[data-testid='vj-job-title']", "[data-testid='company-info-title-row'] h5", "div.jobsearch-JobInfoHeader-title-container h2"]
CSS_SEL_COMPANY = ['[data-testid="company-info-metadata"] a[href*="/cmp/"]', 'div[data-testid="inlineHeader-companyName"]']
CSS_SEL_LOCATION = ['div[data-testid="inlineHeader-companyLocation"]', "[data-testid='jobsearch-JobInfoHeader-companyLocation']"]
CSS_SEL_JOB_REQUIREMENTS = ".simple-job-description-html"
CSS_SEL_JOB_DESCRIPTION = [".simple-job-description-html", ".react-native-html-content", "#jobDescriptionText"]
CSS_SEL_JOB_EASY_APPLY = ["[data-testid='viewjob-indeed-apply']", "#jobsearch-ViewJobButtons-container span.indeed-apply-status-not-applied button"]
# Pay now lives in an aria-labelled node inside the structured summary (no currency literal); legacy selectors stay as fallbacks.
CSS_SEL_JOB_SALARY = ["[data-testid='structured-job-summary'] div[aria-label]", "[data-testid='salary-snippet-container']", "div[aria-label=Salario] span"]
CSS_SEL_JOB_CLOSED = ""

class IndeedNavigator(BaseNavigator):
    def __init__(self, selenium, debug=False):
        super().__init__(selenium, debug)
        self.authenticator = IndeedAuthenticator(selenium)

    def accept_cookies(self):
        self.authenticator.accept_cookies()

    def login(self):
        self.authenticator.login()

    def search(self, keyword: str, location: str, remote: bool, daysOld: int, startPage: int):  # noqa: ARG002 - navigator interface
        logger.info("indeed.search.started", keyword=keyword, location=location, console=f'Searching for "{keyword}" in "{location}"')
        self.selenium.waitUntil_presenceLocatedElement(CSS_SEL_SEARCH_WHAT)
        self.selenium.setFocus(CSS_SEL_SEARCH_WHAT)
        self.selenium.waitAndClick_noError('button[aria-label="Clear what input"]', "Could not clear keyword input", showException=False)
        self.selenium.setFocus(CSS_SEL_SEARCH_WHERE)
        self.selenium.waitAndClick_noError('button[aria-label="Clear location input"]', "Could not clear location input", showException=False)
        sleep(1,1)
        self.selenium.sendKeys(CSS_SEL_SEARCH_WHAT, keyword, clear=True)
        self.selenium.sendKeys(CSS_SEL_SEARCH_WHERE, location, clear=True)
        self.selenium.waitAndClick(CSS_SEL_SEARCH_BTN)
        self.selenium.waitUntilPageIsLoaded()

    def checkNoResults(self):
        self.close_modal()
        return len(self.selenium.getElms(".jobsearch-NoResult-messageContainer")) > 0

    @retry()
    def selectFilters(self, remote: bool, daysOld: int):
        if remote:
            if not len(self.selenium.getElms("#remote_option_remote")) > 0: # already selected
                self.selectOption("#remote_filter_button", "a[role='menuitem'][aria-label='Teletrabajo']")
        if not len(self.selenium.getElms("#fromAge_option_fromAge")) > 0: # already selected
            self.selectOption(f"#fromAge_filter_button", f"a[role='menuitem'][aria-label*='{daysOld}'][aria-label*='días']")

    @retry(exception=ElementClickInterceptedException, exceptionFnc=lambda self, *args, **kwargs: self.close_modal())
    def selectOption(self, cssSel: str, cssSelOption: str):
        self.selenium.waitAndClick(cssSel)
        sleep(1,1)
        self.selenium.waitAndClick(cssSelOption)
        sleep(3,3)

    def clickSortByDate(self):
        self.selenium.waitAndClick(CSS_SEL_SORT_BY_DATE)

    def get_total_results(self, keywords: str) -> int:
        elms = self.selenium.getElms(CSS_SEL_JOB_COUNT)
        total = elms[0].text if elms else str(self.selenium.getTitle() or "")
        nums = re.findall(r'[0-9.,]+', total)
        if not nums:
            logger.warning("indeed.total_results_not_found", keywords=keywords, console=yellow("Could not find total results count"))
            return 0
        total = nums[0]
        printHR()
        logger.info("indeed.results_found", total=total, keywords=keywords, console=green(f"{total} total results for search: {keywords}"))
        printHR()
        return int(total.replace(".", "").replace(",", ""))

    def scroll_to_bottom(self):
        """ pre scroll to bottom to force load of li's """
        print("scrollToBottom... ", end='')
        self.selenium.scrollProgressive(600)
        self.selenium.scrollProgressive(-1200)
        sleep(1, 2)

    @retry(exception=ElementNotInteractableException, exceptionFnc=lambda self, *args, **kwargs: self.close_modal())
    def scroll_jobs_list(self, idx):
        li = self.selenium.getElms(CSS_SEL_JOB_LI)[idx]
        if not li.is_displayed(): # ignore hidden li's
            return False
        self.selenium.scrollIntoView(li)
        return True

    @retry(retries=3, delay=1, raiseException=False, stackTrace=StackTrace.NEVER)
    def click_next_page(self):
        sleep(1, 2)
        self.close_modal()
        self.selenium.waitAndClick(CSS_SEL_NEXT_PAGE_BUTTON)
        return True

    def close_modal(self):
        """ Close modal 'email me with new offers'.  It appears randomly in time after search """
        modals = self.selenium.getElms(CSS_SEL_JOB_MODAL_CLOSE_BTN)
        if modals:
            self.selenium.waitAndClick(modals[0])

    @retry(exception=ElementClickInterceptedException, exceptionFnc=lambda self, *args, **kwargs: self.close_modal())
    def load_job_detail(self, jobLinkElm: WebElement):
        print(yellow("loading..."), end="")
        self.selenium.waitAndClick(jobLinkElm)

    def get_job_link_element(self, idx):
        liElm = self.selenium.getElms(CSS_SEL_JOB_LI)[idx]
        return self.selenium.getElmOf(liElm, CSS_SEL_JOB_LINK)

    def get_job_url(self, element: WebElement) -> str:
        url = element.get_attribute("href")
        return baseScrapper.removeUrlParameter(url, 'cf-turnstile-response')

    def _first_text(self, selectors) -> str:
        for sel in selectors:
            for elm in self.selenium.getElms(sel):
                if text := (elm.text or "").strip():
                    return text
        return ""

    def _first_html(self, selectors) -> str:
        for sel in selectors:
            for elm in self.selenium.getElms(sel):
                if html := elm.get_attribute("innerHTML"):
                    return html
        return ""

    def _extract_job_modality(self) -> str:
        import unicodedata

        def normalize(text):
            normalized = unicodedata.normalize("NFKD", text or "")
            return "".join(ch for ch in normalized if not unicodedata.combining(ch)).casefold().strip()

        tokens = {"teletrabajo", "remoto", "remote", "trabajo hibrido", "hibrido", "hybrid", "trabajo presencial", "presencial", "on site", "onsite", "onsite remote"}
        for elm in self.selenium.getElms('[data-testid="company-info-metadata"] div'):
            text = (elm.text or "").strip()
            if normalize(text) in tokens:
                return text
        return ""


    def _extract_location(self) -> str:
        if text := self._first_text(CSS_SEL_LOCATION):
            return text
        for elm in self.selenium.getElms('[data-testid="company-info-metadata"] div[dir="ltr"]'):
            text = (elm.text or "").strip()
            if "," in text and not elm.find_elements(By.CSS_SELECTOR, "a"):
                return text
        return ""

    def get_job_data(self):
        title = self._first_text(CSS_SEL_JOB_TITLE).removesuffix("\n- job post")
        company = self._first_text(CSS_SEL_COMPANY)
        location = self._extract_location()
        salary = self._first_text(CSS_SEL_JOB_SALARY)
        url = self.selenium.getUrl()
        html = self._first_html(CSS_SEL_JOB_DESCRIPTION)
        modality = self._extract_job_modality()
        if modality:
            html = "Modalidad de trabajo: " + modality + "\n\n" + (html or "")
        # Pay lives in the structured summary, outside the description block, so it is prepended to keep it in the text.
        if salary:
            html = "Salario: " + salary + "\n\n" + (html or "")
        return title, company, location, salary, url, html

    def check_easy_apply(self):
        return any(self.selenium.getElms(sel) for sel in CSS_SEL_JOB_EASY_APPLY)



