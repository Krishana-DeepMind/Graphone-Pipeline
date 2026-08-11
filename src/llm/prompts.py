"""
prompts.py — All LLM prompts for structured data extraction.
These prompts instruct the LLM to extract specific fields from raw text.
"""

STARTUP_EXTRACTION_PROMPT = """You are a data extraction assistant. Extract structured startup information from the following raw text/HTML.

Return ONLY valid JSON matching this exact schema:
{
  "entityName": "string - canonical company name",
  "data": {
    "description": "string - one-line description",
    "employeeCount": "integer or null",
    "founded": "string - year or date",
    "location": "string - city, state/country",
    "website": "string - URL",
    "industry": "string - primary industry",
    "fundingStage": "string - e.g., Seed, Series A, etc."
  }
}

If a field is not found in the text, use null. Do NOT hallucinate or invent data.

Raw text:
{raw_text}
"""

PRODUCT_EXTRACTION_PROMPT = """You are a data extraction assistant. Extract structured product information from the following raw text/HTML.

Return ONLY valid JSON matching this exact schema:
{
  "productName": "string - product name",
  "startupName": "string - parent company name",
  "description": "string - what the product does",
  "pricingModel": "string - one of: FREE, FREEMIUM, PAID, ENTERPRISE",
  "category": "string - product category"
}

If a field is not found, use null. Do NOT hallucinate.

Raw text:
{raw_text}
"""

NEWS_EXTRACTION_PROMPT = """You are a data extraction assistant. Extract structured news article information from the following raw HTML/text.

Return ONLY valid JSON matching this exact schema:
{
  "title": "string - article title",
  "publishedDate": "string - ISO8601 date",
  "fullText": "string - full article text (max 2000 chars)",
  "summary": "string - 2-3 sentence summary",
  "entities_mentioned": ["string - company/product names mentioned"]
}

If a field is not found, use null. Do NOT hallucinate.

Raw text:
{raw_text}
"""

JOB_EXTRACTION_PROMPT = """You are a data extraction assistant. Extract structured job posting information from the following raw text.

Return ONLY valid JSON matching this exact schema:
{
  "title": "string - job title",
  "company": "string - company name",
  "date": "string - ISO8601 posted date",
  "is_remote": "boolean - is this a remote position?",
  "role_family": "string - one of: Engineering, Research, Data, Product, Design, Management, Sales, Marketing, Other",
  "location": "string - job location",
  "salary_range": "string or null"
}

If a field is not found, use null. Do NOT hallucinate.

Raw text:
{raw_text}
"""
