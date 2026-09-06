from __future__ import annotations
import uuid, httpx
from app.adapters.dam_contract import DamHmacSigner
from app.config import settings
class DamIAMClient:
    def __init__(self, base_url: str|None=None):
        self.base_url=(base_url or getattr(settings,'DAM_API_BASE_URL','http://dam-api:8002')).rstrip('/')
        self.signer=DamHmacSigner.from_settings()
    async def create_actor(self, content_user_id: uuid.UUID, email: str, workspace_id: uuid.UUID, content_role: str='content_user', display_name: str|None=None)->dict:
        payload={'contract_version':'dam-content.v1','origin_domain':'content','content_user_id':str(content_user_id),'email':email,'workspace_id':str(workspace_id),'content_role':content_role,'display_name':display_name}
        path='/api/v1/dam/iam/actors'; headers=self.signer.sign(service_id='content',method='POST',path=path,query_items=None,body=payload)
        async with httpx.AsyncClient() as client:
            r=await client.post(self.base_url+path,json=payload,headers=headers,timeout=10); r.raise_for_status(); return r.json()['data']
    async def update_actor(self, actor_id: uuid.UUID, **fields)->dict:
        path=f'/api/v1/dam/iam/actors/{actor_id}'; headers=self.signer.sign(service_id='content',method='PATCH',path=path,query_items=None,body=fields)
        async with httpx.AsyncClient() as client:
            r=await client.patch(self.base_url+path,json=fields,headers=headers,timeout=10); r.raise_for_status(); return r.json()['data']
    async def delete_actor(self, actor_id: uuid.UUID)->dict:
        path=f'/api/v1/dam/iam/actors/{actor_id}'; headers=self.signer.sign(service_id='content',method='DELETE',path=path,query_items=None,body=None)
        async with httpx.AsyncClient() as client:
            r=await client.delete(self.base_url+path,headers=headers,timeout=10); r.raise_for_status(); return r.json()['data']
