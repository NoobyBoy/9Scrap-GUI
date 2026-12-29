import pandas as pd
from Database.dataRequest import *
import taipy.gui.builder as tgb
from .period import defaultStart, defaultEnd, defaultPeriod, periodDays


partSelection = "Most popular"
boolMP = True
boolEvo = False
boolTrends = False

totalPost = 0

period = defaultPeriod
endDateTags = defaultEnd
startDateTags = defaultStart


sliderValues = [0, 20]

resPop = getPopularTag(sliderValues[0], sliderValues[1], startDateTags, endDateTags)
posts = [ (k,v) for k, v in resPop.items()]
data_tagsUsage = pd.DataFrame(resPop["tags"], columns=["Tags","Post Number"])

tagList = [f[0] for f in resPop["tags"]]
tagsHidden = ""

res2 = getTagEvolutionInTime(tagList[0], startDateTags, endDateTags)
data_evol = {
    "date" : [r["average"].strftime('%m/%d/%Y') for r in res2],
    "Post Number" : [r["count"] for r in res2]
}

tagEvol = tagList[0]
allTags = getAllUsedTags(startDateTags, endDateTags)

# button on the page -> value to rank by
trendSortKeys = {"User score": "score", "Slope": "slope", "Percentage": "pct_change"}
trendSort = "User score"

columnsTrend = {
    "Tag": {"title": "Tag"},
    "Users before": {"title": "Users who posted (previous period)", "format": "%.0f"},
    "Users during": {"title": "Users who posted (selected period)", "format": "%.0f"},
    "User score***": {"title": "User score***", "format": "%.1f"},
    "Slope*": {"title": "Slope*", "format": "%.0f posts"},
    "Percentage**": {"title": "Percentage**", "format": "%.0f %%"},
}

def makeTrendTable(resTrend, direction):
    rows = resTrend[direction] if resTrend else []
    arrow = "↗ " if direction == "up" else "↘ "
    return {
        "Tag" : [arrow+r["tag"] for r in rows],
        "Users before": [r["users_before"] for r in rows],
        "Users during": [r["users_during"] for r in rows],
        "User score***": [round(r["score"], 1) for r in rows],
        "Slope*": [r["slope"] for r in rows],
        "Percentage**": [round(r["pct_change"]) for r in rows],
    }

def makeTrendInfo(start, end):
    previous = getPreviousPeriod(start, end)
    if previous is None:
        return (
            "There is not enough data before the selected period to compare it: the first posts are from "
            f"{getFirstDay():%m/%d/%Y}. Choose a shorter or a later period."
        )
    return (
        f"The selected period is compared to the one of the same length just before it, "
        f"from {previous[0]:%m/%d/%Y} to {previous[1]:%m/%d/%Y}"
    )

resTrend = getTagsTrend(startDateTags, endDateTags, 10, trendSortKeys[trendSort])
trendReady = resTrend is not None
trendInfo = makeTrendInfo(startDateTags, endDateTags)
data_trend_up = makeTrendTable(resTrend, "up")
data_trend_down = makeTrendTable(resTrend, "down")

def recalculateState(state):

    state.period = periodDays(state.startDate, state.endDate)
    resPop = getPopularTag(state.sliderValues[0], state.sliderValues[1], state.startDate, state.endDate)
    hidenList = [f for f in resPop["tags"] if f[0] not in state.tagsHidden]
    state.tagList = [f[0] for f in resPop["tags"]]
    state.data_tagsUsage =  pd.DataFrame(hidenList, columns=["Tags", "Post Number" ])

def recalculateEvolChart(state):

    res2 = getTagEvolutionInTime(state.tagEvol, state.startDate, state.endDate)
    state.data_evol = {
        "date" : [r["average"].strftime('%m/%d/%Y') for r in res2],
        "Post Number" : [r["count"] for r in res2]
    }

def recalculateStateEvol(state):

    state.period = periodDays(state.startDate, state.endDate)
    usedTags = getAllUsedTags(state.startDate, state.endDate)
    # keep the selected tag in the list, even if it is rare in the new period
    if state.tagEvol not in usedTags:
        usedTags = sorted(usedTags + [state.tagEvol])
    state.allTags = usedTags
    recalculateEvolChart(state)

def recalculateStateTrend(state):


    state.period = periodDays(state.startDate, state.endDate)

    resTrend = getTagsTrend(state.startDate, state.endDate, 10, trendSortKeys[state.trendSort])
    state.trendReady = resTrend is not None
    state.trendInfo = makeTrendInfo(state.startDate, state.endDate)
    state.data_trend_up = makeTrendTable(resTrend, "up")
    state.data_trend_down = makeTrendTable(resTrend, "down")


def onRangeChange(state, var_name, value):
    state.sliderValues = [int(value[0]), int(value[1])]

    recalculateState(state)

def onTagsHiddenChange(state, var_name, value):
    state.tagsHidden = value

    recalculateState(state)

def onTagEvolChange(state, var_name, value):
    state.tagEvol = value

    recalculateEvolChart(state)

def onTrendSortChange(state, var_name, value):
    state.trendSort = value

    recalculateStateTrend(state)

def onPartSelectionChange(state, var_name, value):

    # the dates may have changed since this view was last open
    if value == "Most popular" :
        recalculateState(state)

    if value == "Evolution":
        recalculateStateEvol(state)

    if value == "Trends":
        recalculateStateTrend(state)

    state.boolMP = value == "Most popular"
    state.boolEvo = value == "Evolution"
    state.boolTrends = value == "Trends"


with tgb.Page() as tags_page:

    tgb.html("br")
    tgb.toggle("{partSelection}", lov="Most popular;Evolution;Trends", on_change=onPartSelectionChange)
    tgb.html("br")

    with tgb.part("card", render="{boolMP}"):
        tgb.text("### Most popular Tags", mode="md")
        with tgb.layout(columns="3% 40% 10% 20%"):
            tgb.part()
            with tgb.part():
                tgb.text("Number of tags range :")
                tgb.slider("{sliderValues}", labels="True",  lov="0;10;20;30;40;50;60;70;80;90;100", on_change=onRangeChange)

            tgb.part()
            with tgb.part() :
                tgb.text("Tag(s) to exclude from the chart :")
                tgb.selector("{tagsHidden}", lov="{tagList}", filter=True, multiple=True, dropdown=True, on_change=onTagsHiddenChange)

        tgb.html("br")

        tgb.chart("{data_tagsUsage}", type="bar", orientation="v", y="Post Number", x="Tags")

    with tgb.part("card", render="{boolEvo}") :
        tgb.text("### Evolution of the Tag", mode="md")
        tgb.selector("{tagEvol}", lov="{allTags}", filter=True, dropdown=True, on_change=onTagEvolChange)
        tgb.chart("{data_evol}", x="date", y="Post Number")

    with tgb.part("card", render="{boolTrends}") :
        tgb.text("### Trend of Tags", mode="md")
        tgb.text("###### {trendInfo}", mode="md")
        tgb.html("br")

        with tgb.part(render="{trendReady}"):
            tgb.text("Rank by :")
            tgb.toggle("{trendSort}", lov="User score;Slope;Percentage", on_change=onTrendSortChange)
            tgb.html("br")
            tgb.table("{data_trend_up}", number_format="%.02f", show_all=True, class_name="stonk", columns="{columnsTrend}")
            tgb.table("{data_trend_down}", number_format="%.02f", show_all=True, class_name="not-stonk", columns="{columnsTrend}")

        tgb.html("br")

        tgb.text("* : Slope represent an absolute growth or decrease")
        tgb.text("** : Percentage represent a relative growth or decrease")
        tgb.text("*** : User score represent how strong the change in number of users is")

