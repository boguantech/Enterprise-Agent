import asyncio
from sqlalchemy import select, desc
from database import async_session_factory
from models.upload_task import UploadTask

async def check():
    async with async_session_factory() as db:
        result = await db.execute(
            select(UploadTask).order_by(desc(UploadTask.created_at)).limit(5)
        )
        tasks = result.scalars().all()
        for t in tasks:
            print(f"ID: {t.id}")
            print(f"Status: {t.status}")
            print(f"Filename: {t.original_filename}")
            print(f"Storage Key: {t.storage_key}")
            print(f"Created: {t.created_at}")
            print(f"Error: {t.error_message}")
            print(f"Media File ID: {t.media_file_id}")
            print("-" * 60)

asyncio.run(check())
