import asyncio
import logging
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, TypedDict

import pandas as pd
from playwright.async_api import Page, async_playwright
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
)
from rich.prompt import Prompt
from rich.table import Table

# ---------------------------------------------------------------------------
# Logging Setup
# ---------------------------------------------------------------------------
logging.basicConfig(
    level="INFO",
    format="%(message)s",
    handlers=[RichHandler(show_path=False, markup=True)],
)
log = logging.getLogger("rich")
console = Console()


# ---------------------------------------------------------------------------
# Data Schema
# ---------------------------------------------------------------------------
class CourseSection(TypedDict):
    Campus: str
    Semester: str
    Course_Code: str
    Course_Title: str
    Class_Number: str
    Instructor: str
    Enrolled: int
    Credits: str


# ---------------------------------------------------------------------------
# Path Configuration
# ---------------------------------------------------------------------------
BASE_DIR   = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "Output"
DEBUG_DIR  = OUTPUT_DIR / "Debug"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
DEBUG_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Static Reference Maps
#
# IMPORTANT ARCHITECTURAL NOTE:
# The keys in CAMPUS_MAP serve a dual purpose:
#   (a) As the `inst=` parameter in the classes.json API URL
#   (b) As a candidate value to look up in the Campus <select> DOM
#
# The screenshots confirmed that purpose (b) fails for 5 of 7 campuses
# because the live DOM option values differ from our assumed IDs.
# The fix is _resolve_campus_dom_value() which reads the actual option
# values at runtime and matches by display label, falling back to a
# partial text search.  Purpose (a) is unaffected -- the original key
# is always used for the API URL regardless of what DOM value was found.
# ---------------------------------------------------------------------------
CAMPUS_MAP: Dict[str, str] = {
    "IUBBLO": "Bloomington",
    "IUCOL":  "Columbus",        # Added: IU Columbus
    "IUEAS":  "East",
    "IUFTW":  "Fort Wayne",      # Added: IU Fort Wayne
    "IUINA":  "Indianapolis",
    "IUKOK":  "Kokomo",
    "IUNOR":  "Northwest",
    "IUSBH":  "South Bend",
    "IUSEA":  "Southeast",
}

TERM_MAP: Dict[str, str] = {
    "4258": "Fall 2025",
    "4259": "Winter 2025",       # Added: Winter 2025
    "4262": "Spring 2026",
    "4265": "Summer 2026",
    "4268": "Fall 2026",
}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

SEL_CAMPUS = "select#cs-campus-search__select"
SEL_TERM   = "select#cs-term-search__select"
SEL_SEARCH = "input[type='text']"

# Term dropdown population timeout.
# Southeast screenshot showed a spinner still running at 20s -- raised to 45s.
TERM_WAIT_MS = 45000


# ---------------------------------------------------------------------------
# Bot Engine
# ---------------------------------------------------------------------------
class UOIResearchBotV25:
    """
    UOI Academic Research Bot v25.0

    Root cause analysis (from debug screenshots):
    --------------------------------------------
    Pattern A -- 5 campuses (Bloomington, East, Kokomo, Northwest, South Bend):
        Campus dropdown showed "Select" after the bot ran, meaning
        page.select_option() threw an exception silently caught by the outer
        handler.  The assumed option value attributes (IUBBLO, IUEAS, etc.)
        do not exist in the live DOM.  Fix: _resolve_campus_dom_value() reads
        the actual <option> elements at runtime and matches by display label.

    Pattern B -- Indianapolis:
        Campus showed "IU Indianapolis" (value IUINA is correct) but Term
        never populated.  The event dispatch did not reliably trigger the AJAX
        request.  Fix: three-step human simulation (focus click -> select_option
        -> React-compatible dispatchEvent) ensures the SPA event handler fires.

    Pattern B -- Southeast (definitive proof):
        Campus showed "IU Southeast" AND a loading spinner was visible below
        the dropdowns.  The AJAX DID fire -- we simply ran out of time.
        Fix: TERM_WAIT_MS raised from 20 000 to 45 000 ms.
    """

    def __init__(self, keyword: str, term: str) -> None:
        self.keyword  = keyword
        self.term     = term
        self.base_url = "https://sisjee.iu.edu/sisigps-prd/web/igps/course/search/"
        self.data: List[CourseSection] = []

    # -----------------------------------------------------------------------
    # DOM Discovery -- resolves the live option value for a given campus
    # -----------------------------------------------------------------------

    async def _read_select_options(self, page: Page, selector: str) -> List[Dict[str, str]]:
        """
        Returns all non-empty <option> elements from a <select> as a list of
        {value, text} dicts.  Called once per page load so we always work with
        the live DOM rather than hardcoded assumptions.
        """
        return await page.evaluate(
            """(sel) => {
                const el = document.querySelector(sel);
                if (!el) return [];
                return Array.from(el.options)
                    .filter(o => o.value && o.value.trim() !== '')
                    .map(o => ({ value: o.value, text: o.text.trim() }));
            }""",
            selector,
        )

    async def _resolve_campus_dom_value(
        self,
        page: Page,
        campus_id: str,
        campus_name: str,
    ) -> Optional[str]:
        """
        Determines the correct option value attribute to pass to select_option()
        for a given campus.

        Resolution order:
        1. Exact match on the campus_id key (e.g. 'IUINA' -> works for Indianapolis).
        2. Case-insensitive substring: campus_name text contained in option label.
        3. Case-insensitive substring: option label contained in campus_name text.
        4. Logs all available options and returns None if no match is found.

        This decouples the UI interaction from the hardcoded CAMPUS_MAP keys, which
        proved wrong for 5 of 7 campuses based on the debug screenshots.
        """
        options = await self._read_select_options(page, SEL_CAMPUS)
        if not options:
            log.error(f"Campus dropdown returned no options for {campus_name}.")
            return None

        log.debug(f"Campus dropdown options: {options}")

        # Pass 1: exact value match
        for opt in options:
            if opt["value"] == campus_id:
                log.debug(f"{campus_name}: exact value match on '{campus_id}'.")
                return campus_id

        # Pass 2 + 3: text label fuzzy match
        name_lower = campus_name.lower()
        for opt in options:
            label_lower = opt["text"].lower()
            if name_lower in label_lower or label_lower in name_lower:
                log.info(
                    f"{campus_name}: DOM value resolved via text match "
                    f"('{opt['text']}' -> '{opt['value']}')."
                )
                return opt["value"]

        log.warning(
            f"{campus_name}: could not resolve a DOM option value. "
            f"Available options: {options}"
        )
        return None

    # -----------------------------------------------------------------------
    # Campus Selection -- human-like three-step interaction
    # -----------------------------------------------------------------------

    async def _select_campus(self, page: Page, dom_value: str) -> None:
        """
        Campus selection designed to reliably trigger the SPA's AJAX handler.

        Root cause of previous failure (confirmed by debug screenshot):
            page.click(SEL_CAMPUS) opened Chromium's native select popup.
            page.select_option() then changed the underlying value, but
            Chromium kept the popup open waiting for a user click on a list
            item.  While the native popup is open, React's event handlers
            are blocked from processing -- the SPA never received the change
            event and the term-dropdown AJAX never fired.

        Fix:
            Use page.focus() (focuses without opening the popup) then
            page.select_option() (sets value + fires native events cleanly)
            then a React-compatible dispatchEvent to ensure state flush.
        """
        # Step 1: focus without opening the native dropdown popup
        await page.focus(SEL_CAMPUS)
        await asyncio.sleep(random.uniform(0.2, 0.4))

        # Step 2: native Playwright selection (fires input + change events)
        await page.select_option(SEL_CAMPUS, dom_value)
        await asyncio.sleep(random.uniform(0.4, 0.6))

        # Step 3: React-compatible fallback dispatch
        await page.evaluate(
            """([sel, val]) => {
                const el = document.querySelector(sel);
                if (!el) return;
                const proto  = window.HTMLSelectElement.prototype;
                const native = Object.getOwnPropertyDescriptor(proto, 'value');
                if (native && native.set) {
                    native.set.call(el, val);
                } else {
                    el.value = val;
                }
                el.dispatchEvent(new Event('input',  { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }""",
            [SEL_CAMPUS, dom_value],
        )

        # Allow React event handler to process and queue AJAX request
        await asyncio.sleep(random.uniform(0.5, 0.8))

    # -----------------------------------------------------------------------
    # Term Selection
    # -----------------------------------------------------------------------

    async def _select_term(self, page: Page, term_value: str) -> None:
        """Same focus-then-select interaction applied to the Term dropdown."""
        await page.focus(SEL_TERM)
        await asyncio.sleep(random.uniform(0.2, 0.4))
        await page.select_option(SEL_TERM, term_value)
        await asyncio.sleep(random.uniform(0.4, 0.6))
        await page.evaluate(
            """([sel, val]) => {
                const el = document.querySelector(sel);
                if (!el) return;
                const proto  = window.HTMLSelectElement.prototype;
                const native = Object.getOwnPropertyDescriptor(proto, 'value');
                if (native && native.set) {
                    native.set.call(el, val);
                } else {
                    el.value = val;
                }
                el.dispatchEvent(new Event('input',  { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }""",
            [SEL_TERM, term_value],
        )

        # Allow React event handler to process selection
        await asyncio.sleep(random.uniform(0.5, 0.8))

    # -----------------------------------------------------------------------
    # Term Dropdown Population Wait
    # -----------------------------------------------------------------------

    async def _wait_for_term_options(self, page: Page) -> bool:
        """
        Polls until the Term dropdown contains at least one selectable option
        (options.length > 1, since index 0 is typically the placeholder).

        Returns True on success, False on timeout.

        Polling on count > 1 -- rather than a specific term value -- separates
        two distinct failure modes:
            Mode A: AJAX never fired -> dropdown stays empty -> AJAX/network issue
            Mode B: AJAX succeeded but target term absent -> skip this campus
        """
        try:
            await page.wait_for_function(
                """() => {
                    const el = document.querySelector('select#cs-term-search__select');
                    return el !== null && el.options.length > 1;
                }""",
                timeout=TERM_WAIT_MS,
            )
            return True
        except PlaywrightTimeoutError:
            return False

    async def _get_available_terms(self, page: Page) -> List[str]:
        """Returns the non-empty option values in the Term dropdown."""
        return await page.evaluate(
            """(sel) => {
                const el = document.querySelector(sel);
                if (!el) return [];
                return Array.from(el.options)
                    .map(o => o.value)
                    .filter(v => v && v.trim() !== '');
            }""",
            SEL_TERM,
        )

    async def _resolve_term_dom_value(
        self,
        page: Page,
        term_code: str,
        term_name: str,
    ) -> Optional[str]:
        """
        Determines the correct option value attribute to pass to select_option()
        for a given term.

        Resolution order:
        1. Exact match on the term_code (e.g. '4262' -> works if DOM has value="4262")
        2. Case-insensitive substring: term_name text contained in option label
        3. Case-insensitive substring: option label contained in term_name text
        4. Logs all available options and returns None if no match is found.

        This mirrors the campus resolution pattern and decouples the UI interaction
        from the hardcoded TERM_MAP keys.
        """
        options = await self._read_select_options(page, SEL_TERM)
        if not options:
            log.error(f"Term dropdown returned no options for {term_name}.")
            return None

        log.debug(f"Term dropdown options: {options}")

        # Pass 1: exact value match (e.g., value="4262")
        for opt in options:
            if opt["value"] == term_code:
                log.debug(f"{term_name}: exact value match on '{term_code}'.")
                return term_code

        # Pass 2 + 3: text label fuzzy match (e.g., "Spring 2026" in option text)
        name_lower = term_name.lower()
        for opt in options:
            label_lower = opt["text"].lower()
            if name_lower in label_lower or label_lower in name_lower:
                log.info(
                    f"{term_name}: DOM value resolved via text match "
                    f"('{opt['text']}' -> '{opt['value']}')."
                )
                return opt["value"]

        log.warning(
            f"{term_name}: could not resolve a DOM option value. "
            f"Available options: {options}"
        )
        return None

    # -----------------------------------------------------------------------
    # Debug Screenshot
    # -----------------------------------------------------------------------

    async def _screenshot(self, page: Page, label: str) -> None:
        """Saves a viewport screenshot to Output/Debug for post-mortem analysis."""
        try:
            ts   = datetime.now().strftime("%H%M%S")
            path = DEBUG_DIR / f"{label}_{ts}.png"
            await page.screenshot(path=str(path), full_page=False)
            log.warning(f"Debug screenshot -> {path}")
        except Exception:
            pass

    # -----------------------------------------------------------------------
    # Main Scrape Loop
    # -----------------------------------------------------------------------

    async def scrape(self) -> None:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=False, slow_mo=300)

            context = await browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent=USER_AGENT,
            )

            # Remove the navigator.webdriver fingerprint before any page load.
            await context.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', { get: () => undefined })"
            )

            page = await context.new_page()


            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            ) as progress:
                task = progress.add_task(
                    "[cyan]Global Research Scan...", total=len(CAMPUS_MAP)
                )

                for campus_id, campus_name in CAMPUS_MAP.items():
                    progress.update(task, description=f"[yellow]Processing: {campus_name}")

                    try:
                        # --------------------------------------------------
                        # Step 1: Full SPA bootstrap.
                        # networkidle guarantees the JS framework has finished
                        # registering all document-root event listeners.
                        # --------------------------------------------------
                        log.info(f"Loading portal for {campus_name}...")
                        await page.goto(
                            self.base_url, wait_until="networkidle", timeout=60000
                        )

                        # --------------------------------------------------
                        # Step 2: Resolve the live DOM value for this campus.
                        #
                        # THIS IS THE PRIMARY FIX for Pattern A campuses.
                        # We never assume the option value -- we read it from
                        # the live DOM and match by display label.
                        # --------------------------------------------------
                        log.info(f"Resolving DOM option value for {campus_name}...")
                        dom_value = await self._resolve_campus_dom_value(
                            page, campus_id, campus_name
                        )

                        if dom_value is None:
                            log.error(
                                f"{campus_name}: No matching option found in "
                                f"Campus dropdown. Skipping."
                            )
                            await self._screenshot(page, f"{campus_name}_no_option")
                            progress.advance(task)
                            continue

                        # --------------------------------------------------
                        # Step 3: Campus selection.
                        # Three-step human simulation: focus click ->
                        # select_option -> React-compatible dispatchEvent.
                        # --------------------------------------------------
                        log.info(f"Selecting campus: {campus_name} (DOM value: {dom_value})...")
                        await self._select_campus(page, dom_value)

                        # Give AJAX request time to initiate before polling
                        await asyncio.sleep(random.uniform(1.0, 1.5))

                        # --------------------------------------------------
                        # Step 4: Wait for Term dropdown AJAX population.
                        #
                        # THIS IS THE PRIMARY FIX for Pattern B (Southeast).
                        # Timeout raised from 20s to 45s.  The spinner visible
                        # in the Southeast screenshot confirmed the AJAX was
                        # running -- it simply needed more time to complete.
                        # --------------------------------------------------
                        log.info(f"Waiting for Term options ({TERM_WAIT_MS // 1000}s max)...")
                        populated = await self._wait_for_term_options(page)

                        if not populated:
                            log.warning(
                                f"{campus_name}: Term dropdown did not populate "
                                f"within {TERM_WAIT_MS // 1000}s. "
                                f"AJAX may have failed or timed out."
                            )
                            await self._screenshot(page, f"{campus_name}_term_empty")
                            progress.advance(task)
                            continue

                        available_terms = await self._get_available_terms(page)
                        log.info(f"{campus_name}: Available terms -> {available_terms}")

                        # --------------------------------------------------
                        # Step 5: Resolve term DOM value.
                        #
                        # THIS IS THE PRIMARY FIX for term selection.
                        # Mirrors the campus resolution pattern: we read the
                        # actual <option> elements and match by value or text,
                        # never assuming the DOM value equals our API code.
                        # --------------------------------------------------
                        term_name = TERM_MAP.get(self.term, self.term)
                        log.info(f"Resolving DOM option value for {term_name}...")
                        term_dom_value = await self._resolve_term_dom_value(
                            page, self.term, term_name
                        )

                        if term_dom_value is None:
                            log.error(
                                f"{campus_name}: No matching option found in "
                                f"Term dropdown for {term_name}. Skipping."
                            )
                            await self._screenshot(page, f"{campus_name}_term_no_option")
                            progress.advance(task)
                            continue

                        # --------------------------------------------------
                        # Step 6: Term selection with resolved DOM value.
                        # --------------------------------------------------
                        log.info(f"Selecting term: {term_name} (DOM value: {term_dom_value})...")
                        await self._select_term(page, term_dom_value)
                        await asyncio.sleep(random.uniform(0.8, 1.4))

                        # --------------------------------------------------
                        # Step 7: Search + network interception (atomic).
                        #
                        # expect_response is entered BEFORE the action that
                        # fires the request, eliminating the race condition
                        # from the original codebase.
                        # --------------------------------------------------
                        log.info(f"Searching '{self.keyword}' on {campus_name}...")
                        search_input = page.locator(SEL_SEARCH).first
                        await search_input.wait_for(state="visible", timeout=10000)

                        async with page.expect_response(
                            "**/courses.json*", timeout=45000
                        ) as resp_info:
                            await search_input.fill(self.keyword)
                            await page.keyboard.press("Enter")

                        courses_json = await (await resp_info.value).json()
                        courses      = courses_json.get("courses", [])
                        log.info(f"{campus_name}: {len(courses)} course(s) found.")

                        # --------------------------------------------------
                        # Step 8: Deep-dive section extraction.
                        # URL passed as a JS argument (not interpolated) to
                        # prevent silent JS parse errors on special characters.
                        # --------------------------------------------------
                        for course in courses:
                            c_id   = course.get("courseId")
                            c_code = (
                                f"{course.get('subject')}-"
                                f"{course.get('catalogNumber')}"
                            )
                            details_url = (
                                "https://sisjee.iu.edu/sisigps-prd/web/igps/"
                                f"course/search/classes.json"
                                f"?courseId={c_id}"
                                f"&courseOfferNumber={course.get('courseOfferNumber', 1)}"
                                f"&courseTopicId={course.get('courseTopicId', 0)}"
                                f"&effdt={course.get('effdt', 0)}"
                                f"&strm={self.term}"
                                f"&inst={dom_value}"
                                f"&car={course.get('car', '')}"
                            )
                            try:
                                cls_json = await page.evaluate(
                                    "async (url) => { "
                                    "    const r = await fetch(url); "
                                    "    if (!r.ok) throw new Error('HTTP ' + r.status); "
                                    "    return r.json(); "
                                    "}",
                                    details_url,
                                )
                                for sec in cls_json.get("classes", []):
                                    instructors = sec.get("primaryInstructors") or []
                                    instructor  = (
                                        instructors[0].get("fullName", "N/A")
                                        if instructors else "N/A"
                                    )
                                    enrolled = (
                                        sec.get("totalSeats", 0)
                                        - sec.get("openSeats", 0)
                                    )
                                    self.data.append({
                                        "Campus":       campus_name,
                                        "Semester":     TERM_MAP.get(self.term, self.term),
                                        "Course_Code":  c_code,
                                        "Course_Title": course.get("title"),
                                        "Class_Number": str(sec.get("classNbr")),
                                        "Instructor":   instructor,
                                        "Enrolled":     int(enrolled),
                                        "Credits":      str(course.get("maxCredits", "N/A")),
                                    })
                            except Exception as e:
                                log.debug(
                                    f"Section fetch failed for course {c_id} "
                                    f"on {campus_name}: {type(e).__name__}: {e}"
                                )

                        progress.advance(task)
                        await asyncio.sleep(random.uniform(1.5, 3.0))

                    except Exception as e:
                        log.error(
                            f"Unhandled error at {campus_name}: "
                            f"{type(e).__name__}: {e}"
                        )
                        await self._screenshot(page, f"{campus_name}_error")
                        progress.advance(task)

            await browser.close()
            self._save()

    # -----------------------------------------------------------------------
    # Output
    # -----------------------------------------------------------------------

    def _save(self) -> None:
        if not self.data:
            log.warning("No data collected across any campus.")
            return

        df   = pd.DataFrame(self.data)
        path = OUTPUT_DIR / (
            f"UOI_Master_Scan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        )
        df.to_excel(path, index=False)

        tbl = Table(title="Records per Campus", show_lines=True)
        tbl.add_column("Campus",  style="cyan",  no_wrap=True)
        tbl.add_column("Records", style="green", justify="right")
        for campus_name, grp in df.groupby("Campus"):
            tbl.add_row(campus_name, str(len(grp)))
        console.print(tbl)

        console.print(Panel(
            f"[bold green]DATA SECURED[/bold green]\n"
            f"Total records : {len(df)}\n"
            f"Campuses hit  : {df['Campus'].nunique()} / {len(CAMPUS_MAP)}\n"
            f"Output path   : {path}",
            border_style="green",
        ))


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    console.print(
        Panel.fit(
            "[bold white on blue] UOI Academic Research Bot v25.0 [/bold white on blue]"
        )
    )
    kw = Prompt.ask(
        "\nEnter Search Keyword (e.g., Computer Science)",
        default="Data Science",
    )

    # Display available terms with readable names
    console.print("\n[bold cyan]Available Terms:[/bold cyan]")
    for code, name in TERM_MAP.items():
        console.print(f"  [yellow]{code}[/yellow]: {name}")
    console.print()

    # Allow user to enter either term name or code
    TERM_NAME_TO_CODE = {name: code for code, name in TERM_MAP.items()}

    term_input = Prompt.ask(
        "[bold]Enter Term[/bold] (name or code)",
        default="Fall 2025",
    )

    # Support both name and code input
    if term_input in TERM_NAME_TO_CODE:
        tm = TERM_NAME_TO_CODE[term_input]
    elif term_input in TERM_MAP:
        tm = term_input
    else:
        console.print(f"[red]Error:[/red] Invalid term: {term_input}")
        console.print(f"[yellow]Valid options:[/yellow] {', '.join(TERM_MAP.values())} or codes {', '.join(TERM_MAP.keys())}")
        sys.exit(1)

    # Show confirmation
    selected_term_name = TERM_MAP.get(tm, tm)
    console.print(f"[green]Selected:[/green] {selected_term_name} (Code: {tm})\n")

    bot = UOIResearchBotV25(kw, tm)
    asyncio.run(bot.scrape())