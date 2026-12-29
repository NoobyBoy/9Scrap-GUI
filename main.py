

import errno
import sys

from taipy.gui import Gui

from Database.download import ensure_db

# must run before dataRequest, which opens the DB
ensure_db()

from Database.dataRequest import *

from Pages.period import defaultStart, defaultEnd, defaultPeriod
from Pages.root import root_page, updateState
from Pages.posts import post_page
from Pages.tags import tags_page
from Pages.home import home_page
from Pages.users import users_page


pages = {
    "/": root_page,
    "Home": home_page,
    "Posts": post_page,
    "Tags": tags_page,
    "Users": users_page,
}


pageTitle = ""
totalPost = 0
period = defaultPeriod
endDate = defaultEnd
startDate = defaultStart
totalPost = getPostNumber(startDate, endDate)
print(f"Loaded {totalPost} posts from {startDate:%Y-%m-%d} to {endDate:%Y-%m-%d}.", flush=True)
page_name = "home"

maxDate = datetime.today() - timedelta(days=1)
minDate = datetime(day=1, month=4, year=2025)

renderDate = False

def on_navigate(state, page_name):
    state.page_name = page_name
    if page_name == "results" and not state.results_ready:
        return "no_results"

    if page_name == "Home":
        state.renderDate = False
        state.pageTitle = ""

    if page_name == "Posts":
        state.renderDate = True
        state.pageTitle = "## Posts Statistics"

    if page_name == "Tags":
        state.renderDate = True
        state.pageTitle = "## Tags Statistics"


    if page_name == "Users":
        # Bot Score covers the whole database, so the dates are useless there
        state.renderDate = state["Users"].partSelectionUsers != "Bot Score"
        state.pageTitle = "## Users Statistics"

    updateState(state)
    
    return page_name

print("Starting the web server, the application will open in your browser...", flush=True)
gui = Gui(pages=pages)
try:
    gui.run(title="9Scrap Data visualiser", favicon="./media/icon.png")
except OSError as error:
    if error.errno != errno.EADDRINUSE:
        raise
    sys.exit(
        f"\nCould not start: {error.strerror}\n"
        "9Scrap-GUI is probably already running. Use the copy that is open in your browser,\n"
        "stop it with Ctrl+C in its terminal, or start on another port: ./launch.sh --port 5001"
    )
