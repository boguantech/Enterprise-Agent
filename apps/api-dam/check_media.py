import asyncio
from database import async_session_factory
from sqlalchemy import select, desc, func
from models.media_file import MediaFile

async def check():
    async with async_session_factory() as db:
        # 统计总数
        result = await db.execute(
            select(func.count()).select_from(MediaFile)
            .where(MediaFile.workspace_id == '9bd50477-d09e-41de-818f-39885f9c09d7')
        )
        total = result.scalar()
        print(f'Total media files: {total}')

        # 查询最新3条
        result2 = await db.execute(
            select(MediaFile)
            .where(MediaFile.workspace_id == '9bd50477-d09e-41de-818f-39885f9c09d7')
            .order_by(desc(MediaFile.created_at))
            .limit(5)
        )
        files = result2.scalars().all()
        print("\nLatest 5 media files:")
        for f in files:
            print(f'{f.id} | {f.original_filename} | {f.created_at}')

asyncio.run(check())
