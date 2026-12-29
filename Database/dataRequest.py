from datetime import date, datetime, timedelta
from functools import lru_cache
import math

from sqlalchemy import create_engine, func, desc
from sqlalchemy.orm import sessionmaker
from .models import *

engine = create_engine('sqlite:///Database/9Scrap.db')
Base.metadata.create_all(engine)

Session = sessionmaker(bind=engine)
session = Session()

def _inPeriod(start, end):
    """Conditions to keep the posts of the period. The first and last days are entirely included."""
    first = datetime(start.year, start.month, start.day)
    after = datetime(end.year, end.month, end.day) + timedelta(days=1)
    return Post.timestamp >= first, Post.timestamp < after


# posts without tags are stored with an empty one
_realTag = post_tag_association.c.tag_id != ""

# posts a tag needs, before and during the period together, to be ranked by slope or percentage
MIN_TREND_POSTS = 40

# with a smaller score, the change is too likely to be chance
MIN_TREND_SCORE = 3


# The DB is only replaced at startup, before this module is loaded, so the cached
# results stay valid until the application stops. Do not modify a returned object:
# the next call gets the same one.

@lru_cache(maxsize=32)
def getPostNumber(start, end):
    return session.query(Post).filter(*_inPeriod(start, end)).count()

@lru_cache(maxsize=32)
def getFormatTypeUsage(start, end):

    counts = dict(
        session.query(Post.type, func.count())
        .filter(*_inPeriod(start, end))
        .group_by(Post.type)
        .all()
    )

    types = {
        "images" : counts.pop("Photo", 0),
        "animated" : counts.pop("Animated", 0),
        "article" : counts.pop("Article", 0),
    }
    counts.pop(None, None)
    types["others"] = sum(counts.values())
    types["other_detail"] = list(counts)
    return types


# up to 100 000 tags for a year, so only keep a few periods
@lru_cache(maxsize=4)
def _tagCounts(start, end):
    """(tag, post count) for every tag used in the period, most used first."""
    count = func.count().label("post_count")
    return (
        session.query(post_tag_association.c.tag_id, count)
        .join(Post, Post.id == post_tag_association.c.post_id)
        .filter(*_inPeriod(start, end), _realTag)
        .group_by(post_tag_association.c.tag_id)
        .order_by(desc(count), post_tag_association.c.tag_id)
        .all()
    )


def getPopularTag(minTag, maxTag, start, end):
    return {"tags" : _tagCounts(start, end)[minTag:maxTag]}


@lru_cache(maxsize=32)
def getMostPostUser(minUser, maxUser, start, end):
    """(user name, post count) of the biggest posters of the period."""

    # count first, to only read the names of the users we return
    top = (
        session.query(Post.user_id, func.count().label("post_count"))
        .filter(*_inPeriod(start, end), Post.user_id.isnot(None))
        .group_by(Post.user_id)
        .order_by(desc("post_count"), Post.user_id)
        .offset(minUser)
        .limit(maxUser - minUser)
        .subquery()
    )

    return (
        session.query(User.name, top.c.post_count)
        .join(top, User.id == top.c.user_id)
        .order_by(desc(top.c.post_count), User.id)
        .all()
    )

def getAllUsedTags(start, end, minpost=10):
    return sorted(tag for tag, count in _tagCounts(start, end) if count > minpost)


@lru_cache(maxsize=32)
def getTagEvolutionInTime(tag, start, end):
    date_start = date(start.year, start.month, start.day)
    date_end = date(end.year, end.month, end.day) + timedelta(days=1)

    total_days_inclusive = (date_end - date_start).days

    # choisir un nombre de buckets entre 15 et 30
    # ici on vise ~20 mais on ajuste si trop petit ou trop grand
    bucket_size = max(1, round(total_days_inclusive / 20))
    nb_buckets = round(total_days_inclusive / bucket_size)

    # taille d'un bucket (même pour tous)
    bin_days = total_days_inclusive / nb_buckets

    bin_expr = func.floor(
        (func.julianday(Post.timestamp) - func.julianday(date_start)) / bin_days
    ).label("bucket")

    rows = (
        session.query(
            bin_expr,
            func.count(Post.id).label("count")
        )
        .join(post_tag_association, Post.id == post_tag_association.c.post_id)
        .filter(
            post_tag_association.c.tag_id == tag,
            Post.timestamp >= date_start,
            Post.timestamp < date_end
        )
        .group_by(bin_expr)
        .order_by(bin_expr)
        .all()
    )

    bucket_dict = {b: c for b, c in rows}

    points = []
    for b in range(nb_buckets):
        start_bucket = date_start + timedelta(days=round(b * bin_days))
        end_bucket = date_start + timedelta(days=round((b + 1) * bin_days) - 1)
        if end_bucket > date_end:
            end_bucket = date_end

        average_date = start_bucket + (end_bucket - start_bucket) / 2

        points.append({
            "start": start_bucket,
            "end": end_bucket,
            "average": average_date,
            "count": int(bucket_dict.get(b, 0))
        })

    return points


@lru_cache(maxsize=1)
def getFirstDay():
    """Date of the oldest post. The posts without a date are stored in 1970."""
    return session.query(func.min(Post.timestamp)).filter(Post.timestamp >= datetime(2000, 1, 1)).scalar()


def getPreviousPeriod(start, end):
    """First and last days of the period of the same length just before, or None without enough data."""
    first = datetime(start.year, start.month, start.day)
    days = (datetime(end.year, end.month, end.day) - first).days + 1
    previous_start = first - timedelta(days=days)
    if previous_start.date() < getFirstDay().date():
        return None
    return previous_start, first - timedelta(days=1)


def _activeUsers(start, end):
    return session.query(func.count(Post.user_id.distinct())).filter(*_inPeriod(start, end)).scalar()


def _trendScore(before, during, active_before, active_during):
    """How unusual the change in the share of users is: a log odds ratio divided by its standard error."""
    change = (
        math.log((during + 0.5) / (active_during - during + 0.5))
        - math.log((before + 0.5) / (active_before - before + 0.5))
    )
    return change / math.sqrt(1 / (during + 0.5) + 1 / (before + 0.5))


@lru_cache(maxsize=4)
def _tagTrends(start, end):
    """Compare the period to the one just before, for each tag. None without enough data."""
    previous = getPreviousPeriod(start, end)
    if previous is None:
        return None

    during = (Post.timestamp >= datetime(start.year, start.month, start.day)).label("during")
    tag_id = post_tag_association.c.tag_id

    rows = (
        session.query(tag_id, during, func.count(), func.count(Post.user_id.distinct()))
        .join(Post, Post.id == post_tag_association.c.post_id)
        .filter(*_inPeriod(previous[0], end), _realTag)
        .group_by(tag_id, during)
        .all()
    )

    # for each tag, [before, during]
    posts = {}
    users = {}
    for tag, is_during, post_count, user_count in rows:
        posts.setdefault(tag, [0, 0])[int(is_during)] = post_count
        users.setdefault(tag, [0, 0])[int(is_during)] = user_count

    active_before = _activeUsers(*previous)
    active_during = _activeUsers(start, end)

    results = []
    for tag, (posts_before, posts_during) in posts.items():
        # too rare for every ranking, and most of the tags
        if posts_before + posts_during < 10:
            continue

        # Variation en pourcentage
        if posts_before == 0:
            pct_change = 100.0
        else:
            pct_change = ((posts_during - posts_before) / posts_before) * 100

        users_before, users_during = users[tag]
        results.append({
            "tag": tag,
            "posts_before": posts_before,
            "posts_during": posts_during,
            "users_before": users_before,
            "users_during": users_during,
            "slope": posts_during - posts_before,
            "pct_change": pct_change,
            "score": _trendScore(users_before, users_during, active_before, active_during),
        })

    return results


def getTagsTrend(start, end, top_n=10, sortby="score"):
    """The tags that grew and dropped the most, by "score", "slope" or "pct_change".

    None without enough data before the period.
    """
    results = _tagTrends(start, end)
    if results is None:
        return None

    if sortby == "score":
        # the share of users can drop while their number grows: the tag is not dropping then
        up = [r for r in results if r["score"] >= MIN_TREND_SCORE and r["users_during"] > r["users_before"]]
        down = [r for r in results if r["score"] <= -MIN_TREND_SCORE and r["users_during"] < r["users_before"]]
    else:
        common = [r for r in results if r["posts_before"] + r["posts_during"] >= MIN_TREND_POSTS]
        up = [r for r in common if r["slope"] > 0]
        down = [r for r in common if r["slope"] < 0]

    # the slope decides between equal percentages
    def rank(r):
        return r[sortby], r["slope"]

    return {
        "up": sorted(up, key=rank, reverse=True)[:top_n],
        "down": sorted(down, key=rank)[:top_n],
    }


@lru_cache(maxsize=1)
def getAllUsers(minPost=5):
    """Names of the users with at least minPost posts."""

    active = (
        session.query(Post.user_id)
        .group_by(Post.user_id)
        .having(func.count() >= minPost)
        .subquery()
    )
    rows = (
        session.query(User.name)
        .join(active, User.id == active.c.user_id)
        .filter(User.name.isnot(None))
        .order_by(desc(User.maxPostperDay), User.id)
        .all()
    )

    # some names are used by several users
    return list(dict.fromkeys(name for (name,) in rows))


@lru_cache(maxsize=32)
def getUserBotScore(username):

    user = session.query(User).filter(User.name == username).first()
    if not user:
        return None

    # Nombre de posts total
    posts_count = session.query(func.count(Post.id)).filter(Post.user_id == user.id).scalar()

    # Top 10 tags les plus utilisés par le user
    top_tags = (
        session.query(post_tag_association.c.tag_id, func.count().label("count"))
        .join(Post, Post.id == post_tag_association.c.post_id)
        .filter(Post.user_id == user.id, _realTag)
        .group_by(post_tag_association.c.tag_id)
        .order_by(desc("count"), post_tag_association.c.tag_id)
        .limit(10)
        .all()
    )

    # Top 5 catégories les plus utilisées par le user
    top_categories = (
        session.query(Post.category, func.count(Post.id).label("count"))
        .filter(Post.user_id == user.id)
        .group_by(Post.category)
        .order_by(desc("count"))
        .limit(5)
        .all()
    )

    # Format résultat
    return {
        "user": user.json,
        "posts_count": posts_count,
        "top_tags": [{"tag": name, "count": count} for name, count in top_tags],
        "top_categories": [{"category": cat, "count": count} for cat, count in top_categories],
    }
