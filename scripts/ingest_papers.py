"""Fetch arXiv papers, parse PDFs, store and index one paper at a time.

Run inside the API container:

    docker compose exec api python /tmp/ingest_papers.py 1
"""

import asyncio
import logging
import sys
from pathlib import Path

for root in (Path("/app"), Path(__file__).resolve().parent.parent):
    if (root / "src").is_dir():
        sys.path.insert(0, str(root))
        break

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("ingest")


def _paper_to_index_dict(paper) -> dict:
    return {
        "id": str(paper.id),
        "arxiv_id": paper.arxiv_id,
        "title": paper.title,
        "authors": paper.authors,
        "abstract": paper.abstract,
        "categories": paper.categories,
        "published_date": paper.published_date,
        "raw_text": paper.raw_text,
        "sections": paper.sections,
    }


async def main(max_results: int = 1) -> None:
    from src.db.factory import make_database
    from src.models.paper import Paper
    from src.services.arxiv.factory import make_arxiv_client
    from src.services.indexing.factory import make_hybrid_indexing_service
    from src.services.metadata_fetcher import make_metadata_fetcher
    from src.services.pdf_parser.factory import make_pdf_parser_service

    database = make_database()
    arxiv_client = make_arxiv_client()
    pdf_parser = make_pdf_parser_service()
    fetcher = make_metadata_fetcher(arxiv_client, pdf_parser)
    indexing_service = make_hybrid_indexing_service()

    logger.info("Fetching metadata for %s cs.AI papers", max_results)
    papers = await arxiv_client.fetch_papers(max_results=max_results, sort_by="submittedDate", sort_order="descending")
    if not papers:
        logger.warning("No papers returned from arXiv")
        return

    download_sem = asyncio.Semaphore(1)
    parse_sem = asyncio.Semaphore(1)

    for i, paper in enumerate(papers, 1):
        logger.info("[%s/%s] Processing %s — %s", i, len(papers), paper.arxiv_id, paper.title[:80])
        download_ok, parsed = await fetcher._download_and_parse_pipeline(paper, download_sem, parse_sem)
        if not download_ok:
            logger.error("[%s/%s] Download failed for %s", i, len(papers), paper.arxiv_id)
            continue

        parsed_map = {paper.arxiv_id: parsed} if parsed else {}
        with database.get_session() as session:
            stored = fetcher._store_papers_to_db([paper], parsed_map, session)
            logger.info("[%s/%s] Stored %s rows for %s", i, len(papers), stored, paper.arxiv_id)
            db_paper = session.query(Paper).filter(Paper.arxiv_id == paper.arxiv_id).one_or_none()
            if not db_paper or not db_paper.pdf_processed or not db_paper.raw_text:
                logger.warning("[%s/%s] Skipping index; no parsed text for %s", i, len(papers), paper.arxiv_id)
                continue
            paper_dict = _paper_to_index_dict(db_paper)

        logger.info("[%s/%s] Indexing %s into OpenSearch", i, len(papers), paper.arxiv_id)
        stats = await indexing_service.index_papers_batch(papers=[paper_dict], replace_existing=True)
        logger.info("[%s/%s] Index result for %s: %s", i, len(papers), paper.arxiv_id, stats)

    logger.info("Ingest finished")


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    asyncio.run(main(max_results=count))
