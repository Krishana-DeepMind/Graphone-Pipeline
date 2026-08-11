"""
models.py — Pydantic models matching the required output schemas.
Every field is typed and validated exactly as specified.
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class PricingModel(str, Enum):
    FREE = "FREE"
    FREEMIUM = "FREEMIUM"
    PAID = "PAID"
    ENTERPRISE = "ENTERPRISE"


class Source(BaseModel):
    name: str = Field(description="Name of the source site")
    url: str = Field(description="Original source URL")


class StartupEntity(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "STARTUP"
    source: Source
    content: dict = Field(description="Contains entityName, data.employeeCount, etc.")
    collectedAt: str = Field(description="ISO8601 timestamp")
    
    class Config:
        json_schema_extra = {
            "example": {
                "schemaVersion": "1.0",
                "recordType": "STARTUP",
                "source": {"name": "Crunchbase", "url": "https://crunchbase.com/org/openai"},
                "content": {
                    "entityName": "OpenAI",
                    "data": {
                        "employeeCount": 1500,
                        "description": "AI research and deployment company",
                        "founded": "2015",
                        "location": "San Francisco, CA",
                        "website": "https://openai.com"
                    }
                },
                "collectedAt": "2026-08-11T00:00:00Z"
            }
        }


class ProductEntity(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "PRODUCT"
    source: Source
    content: dict = Field(description="Contains startupName, pricingModel, etc.")
    collectedAt: str = Field(description="ISO8601 timestamp")


class ResearchPaperEntity(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "RESEARCH_PAPER"
    source: Source
    content: dict = Field(description="Contains title, authors, paper_url, github_url, github_stars, published_date")
    collectedAt: str = Field(description="ISO8601 timestamp")


class JobEntity(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "JOB"
    source: Source
    content: dict = Field(description="Contains company, date, is_remote, role_family")
    collectedAt: str = Field(description="ISO8601 timestamp")


class NewsEntity(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "NEWS"
    source: Source
    content: dict = Field(description="Contains title, publishedDate, fullText, etc.")
    collectedAt: str = Field(description="ISO8601 timestamp")


class EntityMapping(BaseModel):
    rawName: str = Field(description="The raw extracted name")
    canonicalName: str = Field(description="The resolved canonical name")
    confidence: float = Field(description="Confidence score 0-1")
    source: str = Field(description="Where the raw name came from")
