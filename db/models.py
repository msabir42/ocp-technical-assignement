import enum

from db.connect import Base
from sqlalchemy import (
    Column, DateTime, Float, Integer, LargeBinary,
    Text, ForeignKey, Table
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import relationship


class SourceType(str, enum.Enum):
    RSS = "rss"
    HTML = "html"
    API = "api"


class Priority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Source(Base):
    __tablename__ = "source"

    id = Column(Integer, primary_key=True)
    name = Column(Text, nullable=False)
    url = Column(Text, unique=True, nullable=False)
    type = Column(SQLEnum(SourceType), nullable=False)

    articles = relationship("Article", back_populates="source")


article_insights = Table(
    "article_insights",
    Base.metadata,
    Column("article_id", ForeignKey("articles.id"), primary_key=True),
    Column("insight_id", ForeignKey("insights.id"), primary_key=True)
)


class Topic(Base):
    __tablename__ = "topics"

    slug = Column(Text, primary_key=True)
    name = Column(Text, nullable=False)
    query = Column(Text)


class Article(Base):
    __tablename__ = "articles"

    id = Column(Integer, primary_key=True)
    title = Column(Text, nullable=False)
    body = Column(Text)
    embedding = Column(LargeBinary)
    topic = Column(Text, ForeignKey("topics.slug"))
    topic_score = Column(Float)
    url = Column(Text, unique=True, nullable=False)
    published_at = Column(DateTime)
    source_id = Column(Integer, ForeignKey("source.id"), nullable=False)

    source = relationship("Source", back_populates="articles")
    insights = relationship(
        "Insight",
        secondary=article_insights,
        back_populates="articles"
    )


class Insight(Base):
    @property
    def top_topic_score(self):
        return max((a.topic_score for a in self.articles if a.topic_score is not None), default=None)

    __tablename__ = "insights"

    id = Column(Integer, primary_key=True)
    title = Column(Text, nullable=False)
    material = Column(Text, nullable=False)
    reported_facts = Column(Text, nullable=False)
    inferred_impact = Column(Text, nullable=False)
    priority = Column(SQLEnum(Priority), nullable=False)
    priority_reason = Column(Text, nullable=False)

    articles = relationship(
        "Article",
        secondary=article_insights,
        back_populates="insights"
    )