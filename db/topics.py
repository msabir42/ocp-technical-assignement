from sqlalchemy.dialects.sqlite import insert

from db.models import Topic


DEFAULT_TOPICS = {
    "sulfur": "Sulfur and sulphur markets, sulfuric acid prices, production, plant shutdowns and exports.",
    "ammonia": "Ammonia and nitrogen fertilizer production, prices, urea supply and ammonia plant outages.",
    "phosphates": "Phosphate rock, phosphoric acid and phosphate fertilizer supply, DAP and MAP prices and exports.",
    "natural_gas": "Natural gas prices, LNG supply deals and shipments, gas production, storage and pipeline supply.",
    "logistics": "Supply chain disruptions, port closures, freight rates, shipping delays and fertilizer trade restrictions.",
    "fertilizers": "Global fertilizer and fertiliser market prices, production, imports and exports.",
    "other": None,
}


def seed_topics(engine):
    Topic.__table__.create(engine, checkfirst=True)
    with engine.begin() as conn:
        for slug, query in DEFAULT_TOPICS.items():
            name = slug.replace("_", " ").title()
            conn.execute(
                insert(Topic).values(slug=slug, name=name, query=query)
                .on_conflict_do_nothing(index_elements=[Topic.slug])
            )
