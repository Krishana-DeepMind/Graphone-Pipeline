"""
run_pipeline.py — Main entry point for the GraphOne data pipeline.
Orchestrates all phases: scraping → LLM extraction → entity resolution → export.
"""
import sys
import os
import json
import asyncio
from datetime import datetime, timezone

# Fix Windows console unicode printing issues
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from src.config import Config
from src.logger import setup_logger, get_logger
from src.scrapers.startup_scraper import StartupScraper
from src.scrapers.product_scraper import ProductScraper
from src.scrapers.paper_scraper import PaperScraper
from src.scrapers.news_scraper import NewsScraper
from src.scrapers.job_scraper import JobScraper
from src.llm.llm_orchestrator import LLMOrchestrator
from src.entity.resolver import EntityResolver
from src.output.excel_exporter import ExcelExporter


async def main():
    # Initialize
    setup_logger()
    logger = get_logger("pipeline")
    logger.info("pipeline_starting", timestamp=datetime.now(timezone.utc).isoformat())
    
    os.makedirs(Config.OUTPUT_DIR, exist_ok=True)
    
    # Initialize components
    llm = LLMOrchestrator()
    resolver = EntityResolver()
    
    # ============================================================
    # PHASE I: Massive One-Time Data Acquisition
    # ============================================================
    logger.info("phase_1_starting", description="Massive data acquisition")
    
    startup_scraper = StartupScraper()
    product_scraper = ProductScraper()
    paper_scraper = PaperScraper()
    
    # Run all Phase I scrapers concurrently
    phase1_results = await asyncio.gather(
        startup_scraper.run(),
        product_scraper.run(),
        paper_scraper.run(),
        return_exceptions=True
    )
    
    startups = phase1_results[0] if isinstance(phase1_results[0], list) else []
    products = phase1_results[1] if isinstance(phase1_results[1], list) else []
    papers = phase1_results[2] if isinstance(phase1_results[2], list) else []
    
    logger.info("phase_1_complete", startups=len(startups), products=len(products), papers=len(papers))
    
    # ============================================================
    # PHASE II: High-Fidelity Signal Ingestion (24hr fresh)
    # ============================================================
    logger.info("phase_2_starting", description="Fresh signal ingestion")
    
    news_scraper = NewsScraper()
    job_scraper = JobScraper()
    
    phase2_results = await asyncio.gather(
        news_scraper.run(),
        job_scraper.run(),
        return_exceptions=True
    )
    
    news = phase2_results[0] if isinstance(phase2_results[0], list) else []
    jobs = phase2_results[1] if isinstance(phase2_results[1], list) else []
    
    logger.info("phase_2_complete", news=len(news), jobs=len(jobs))
    
    # ============================================================
    # PHASE IV: Entity Resolution
    # ============================================================
    logger.info("phase_4_starting", description="Entity resolution")
    
    # Resolve entity names in startups
    for startup in startups:
        entity_name = startup.get("content", {}).get("entityName", "")
        if entity_name:
            canonical, confidence = resolver.resolve(entity_name, source=startup.get("source", {}).get("name", ""))
            startup["content"]["entityName"] = canonical
    
    # Resolve company names in products
    for product in products:
        startup_name = product.get("content", {}).get("startupName", "")
        if startup_name:
            canonical, confidence = resolver.resolve(startup_name, source=product.get("source", {}).get("name", ""))
            product["content"]["startupName"] = canonical
    
    # Resolve company names in jobs
    for job in jobs:
        company = job.get("content", {}).get("company", "")
        if company:
            canonical, confidence = resolver.resolve(company, source=job.get("source", {}).get("name", ""))
            job["content"]["company"] = canonical
    
    entity_mapping = resolver.get_mapping_log()
    
    logger.info("phase_4_complete", 
                total_mappings=len(entity_mapping),
                resolver_stats=resolver.get_stats())
    
    # ============================================================
    # Save to JSON files (local backup)
    # ============================================================
    all_data = {
        "startups": startups,
        "products": products,
        "papers": papers,
        "jobs": jobs,
        "news": news,
        "entity_mapping": entity_mapping,
    }
    
    for key, data in all_data.items():
        filepath = os.path.join(Config.OUTPUT_DIR, f"{key}.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info("saved_to_file", file=filepath, records=len(data))
    
    # ============================================================
    # Export to Excel
    # ============================================================
    try:
        logger.info("exporting_to_excel")
        exporter = ExcelExporter(filename="graphone_data_v2.xlsx")
        exporter.export_all(all_data)
        logger.info("excel_export_success")
    except Exception as e:
        logger.error("excel_export_failed", error=str(e))
        logger.info("data_saved_locally_in_output_directory")
    
    # ============================================================
    # Final Summary
    # ============================================================
    logger.info("="*60)
    logger.info("PIPELINE COMPLETE")
    logger.info("="*60)
    logger.info("results_summary", 
                startups=len(startups),
                products=len(products),
                papers=len(papers),
                news=len(news),
                jobs=len(jobs),
                entity_mappings=len(entity_mapping))
    logger.info("llm_stats", stats=llm.get_stats())
    logger.info("entity_resolution_stats", stats=resolver.get_stats())


if __name__ == "__main__":
    asyncio.run(main())
