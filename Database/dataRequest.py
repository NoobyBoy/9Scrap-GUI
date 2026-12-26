from datetime import date, datetime, timedelta
from functools import lru_cache

from sqlalchemy import create_engine, func, desc, cast
from sqlalchemy.orm import sessionmaker
from .models import *

engine = create_engine('sqlite:///Database/9Scrap.db')
Base.metadata.create_all(engine)

Session = sessionmaker(bind=engine)
session = Session()

# The DB is only replaced at startup, before this module is loaded, so the cached
# results stay valid until the application stops. Do not modify a returned object:
# the next call gets the same one.

@lru_cache(maxsize=32)
def getPostNumber(start, end):
    return session.query(Post).filter(Post.timestamp >= start).filter(Post.timestamp <= end).count()

@lru_cache(maxsize=32)
def getFormatTypeUsage(start, end):

    counts = dict(
        session.query(Post.type, func.count())
        .filter(Post.timestamp >= start, Post.timestamp <= end)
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
        .filter(Post.timestamp >= start, Post.timestamp <= end)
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
        .filter(Post.timestamp >= start, Post.timestamp <= end, Post.user_id.isnot(None))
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
            Post.timestamp <= date_end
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


@lru_cache(maxsize=4)
def _tagTrends(start, end):
    """Compare the first and the second half of the period, for each tag."""
    total_days = (end - start).days + 1
    half_days = total_days / 2

    half_expr = cast(
        (func.julianday(Post.timestamp) - func.julianday(start)) / half_days,
        Integer
    ).label("half")
    tag_id = post_tag_association.c.tag_id

    rows = (
        session.query(tag_id, half_expr, func.count())
        .join(Post, Post.id == post_tag_association.c.post_id)
        .filter(Post.timestamp >= start, Post.timestamp <= end)
        .group_by(tag_id, half_expr)
        .order_by(tag_id, half_expr)
        .having(func.count() >= 20)
        .all()
    )

    tag_halves = {}
    for tag, half, count in rows:
        tag_halves.setdefault(tag, {})[half] = count

    results = []
    for tag, counts in tag_halves.items():
        first_val = counts.get(0, 0)
        last_val = counts.get(1, 0)

        if first_val == 0 and last_val == 0:
            continue

        # Variation en pourcentage
        if first_val == 0:
            pct_change = 100.0
        else:
            pct_change = ((last_val - first_val) / first_val) * 100

        results.append({
            "tag": tag,
            "slope": last_val - first_val,
            "pct_change": pct_change,
            "total": first_val + last_val,
            "first_bucket": first_val,
            "last_bucket": last_val
        })

    return results


def getTagsTrend(start, end, top_n=10, sortby="slope"):
    results = _tagTrends(start, end)

    # Top croissance
    top_up = sorted(results, key=lambda x: x[sortby], reverse=True)[:top_n]

    # Top baisse
    top_down = sorted(results, key=lambda x: x[sortby])[:top_n]

    return {"up": top_up, "down": top_down}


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
        .filter(Post.user_id == user.id)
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
