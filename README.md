# UOI Academic Research Bot

A high-fidelity academic data acquisition engine for the Indiana University Course Portal.

## Project Scope

This Python-based web scraper automates the retrieval of course metadata, instructor assignments, and live enrollment data across all nine Indiana University campuses:

- IU Bloomington
- IU Columbus
- IU East
- IU Fort Wayne
- IU Indianapolis
- IU Kokomo
- IU Northwest
- IU South Bend
- IU Southeast

## Functionality

The bot navigates the IU Course Search portal (a React-based Single Page Application) and:

1. Selects each campus from the dropdown menu
2. Waits for term options to populate via AJAX
3. Selects the specified academic term
4. Searches for courses matching a keyword
5. Intercepts network responses to capture course data
6. Fetches detailed section information (instructor, enrollment, class numbers)
7. Consolidates data from all campuses into a single Excel file

## Technical Architecture

- **Framework**: Python 3.12+ with Playwright async API
- **Browser Automation**: Chromium with anti-detection measures
- **Data Strategy**: Network interception (captures courses.json and classes.json)
- **UI Approach**: Three-step human simulation for dropdown interaction
- **Output Format**: Pandas DataFrame exported to Excel (OpenPyXL)
- **Progress Display**: Rich library for terminal UI and logging

## Installation

1. Clone the repository
2. Install dependencies:
   ```bash
   pip install playwright pandas openpyxl rich
   playwright install chromium
   ```

## Usage

```bash
python main.py
```

You will be prompted for:
- **Search keyword** (e.g., "Computer Science", "Data Science")
- **Academic term** (e.g., "Fall 2025", "Spring 2026")

The bot will process all campuses and generate an Excel file in the Output directory.

## Output

- **Excel file**: `Output/[Keyword]_[Term]_[Timestamp].xlsx`
- **Debug screenshots**: `Output/Debug/[Campus]_[status]_[timestamp].png`

Example output columns:
- Campus
- Course Code
- Course Title
- Class Number
- Instructor
- Enrollment Count

## Known Limitations

- Requires stable internet connection
- Portal must be accessible (not in maintenance mode)
- Some campuses may not offer all terms
- Execution time: approximately 1-2 minutes per campus

## Operational Constraints

- **Non-headless execution** for debugging visibility
- **Randomized delays** (0.3-1.5s) to simulate human behavior
- **45-second timeout** for AJAX responses
- **Removal of navigator.webdriver flag** for stealth

## Troubleshooting

### Term dropdown does not populate

Possible causes and solutions:
- Check internet connection stability
- Verify portal is accessible at [https://sisjee.iu.edu/sisigps-prd/web/igps/course/search/](https://sisjee.iu.edu/sisigps-prd/web/igps/course/search/)
- Review debug screenshots in `Output/Debug/`
- Increase `TERM_WAIT_MS` constant in main.py (currently 45000ms)

### Course search returns no results

Possible causes and solutions:
- Verify the keyword exists in the course catalog
- Check if the selected term is offered at the campus
- Review network traffic for `courses.json` response
- Try a different search keyword (e.g., "Computer" instead of "Computer Science")

### Script crashes or hangs

Possible causes and solutions:
- Ensure Chromium is installed: `playwright install chromium`
- Check Python version is 3.12 or higher
- Review error logs for specific exceptions
- Delete browser cache and retry

## Technical Details

### React State Management

The IU Course Portal uses React's asynchronous state management system. When a campus is selected:

1. React's event handler processes the change event
2. Component state is updated asynchronously
3. A `useEffect` hook triggers an AJAX request to fetch term options
4. The response populates the Term dropdown

The scraper accounts for this by introducing strategic delays:
- 0.5-0.8s after event dispatch (React handler execution)
- 1.0-1.5s before polling (AJAX initiation)

### Network Interception

Rather than scraping the DOM, the bot intercepts network responses:
- `courses.json`: Contains course IDs, titles, and metadata
- `classes.json`: Contains section details (instructor, enrollment)

This approach is more reliable than DOM parsing and captures data before rendering.

### Three-Step Human Simulation

To trigger React's event handlers reliably:
1. **Focus click**: Simulates user clicking the dropdown
2. **Native selection**: Uses Playwright's `select_option()` to fire browser events
3. **React dispatch**: Manually dispatches `input` and `change` events for React's synthetic event system

## License

For educational and research purposes only. Respect the Indiana University terms of service and usage policies.

## Support

For issues, bugs, or feature requests, review the debug screenshots and logs before reporting. Include:
- Python version
- Playwright version
- Error message or unexpected behavior
- Debug screenshots from `Output/Debug/`
