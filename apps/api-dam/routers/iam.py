import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from dependencies.service_auth import verify_content_hmac
from models.user import User, Workspace, WorkspaceMember
from schemas.iam import CreateActorRequest, UpdateActorRequest, CreateActorResponse
router=APIRouter(prefix='/iam', tags=['iam'])
@router.post('/actors', response_model=CreateActorResponse)
async def create_actor(data: CreateActorRequest, db: AsyncSession=Depends(get_db), _: str=Depends(verify_content_hmac)):
    result=await db.execute(select(User).where(User.email==str(data.email))); user=result.scalar_one_or_none()
    if user is None:
        user=User(email=str(data.email), display_name=data.display_name or '', hashed_password='', status='active'); db.add(user); await db.flush()
    ws=await db.get(Workspace,data.workspace_id)
    if ws is None:
        ws=Workspace(id=data.workspace_id,name='Content Workspace',content_enabled=True); db.add(ws); await db.flush()
    member=(await db.execute(select(WorkspaceMember).where(WorkspaceMember.user_id==user.id,WorkspaceMember.workspace_id==data.workspace_id))).scalar_one_or_none()
    if member is None: db.add(WorkspaceMember(user_id=user.id,workspace_id=data.workspace_id,content_role=data.content_role))
    await db.commit()
    return {'data':{'actor_id':str(user.id),'email':user.email},'meta':{'contract_version':'dam-content.v1'}}
@router.patch('/actors/{actor_id}', response_model=CreateActorResponse)
async def update_actor(actor_id: uuid.UUID, data: UpdateActorRequest, db: AsyncSession=Depends(get_db), _: str=Depends(verify_content_hmac)):
    user=await db.get(User,actor_id)
    if user is None: raise HTTPException(404,'actor not found')
    if data.email is not None: user.email=str(data.email)
    if data.display_name is not None: user.display_name=data.display_name
    await db.commit(); return {'data':{'actor_id':str(user.id),'email':user.email},'meta':{'contract_version':'dam-content.v1'}}
@router.delete('/actors/{actor_id}')
async def delete_actor(actor_id: uuid.UUID, db: AsyncSession=Depends(get_db), _: str=Depends(verify_content_hmac)):
    user=await db.get(User,actor_id)
    if user is None: raise HTTPException(404,'actor not found')
    user.status='disabled'; await db.commit(); return {'data':{'actor_id':str(user.id),'deleted':True},'meta':{'contract_version':'dam-content.v1'}}

@router.get('/actors/{actor_id}', response_model=CreateActorResponse)
async def get_actor(actor_id: uuid.UUID, db: AsyncSession=Depends(get_db), _: str=Depends(verify_content_hmac)):
    user = await db.get(User, actor_id)
    if user is None or user.status != 'active':
        raise HTTPException(404, 'ACTOR_NOT_FOUND')
    member = (await db.execute(select(WorkspaceMember).where(WorkspaceMember.user_id == actor_id))).scalars().first()
    return {'data': {'actor_id': str(user.id), 'email': user.email, 'display_name': user.display_name,
                     'dam_role': member.dam_role if member else 'dam_pending', 'enabled': True},
            'meta': {'contract_version': 'dam-content.v1'}}
