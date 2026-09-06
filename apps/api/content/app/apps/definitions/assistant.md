---
app_id: assistant
name: AI助手
name_en: AI Assistant
slug: assistant
description: 合并会话、知识库选择、角色、推荐任务和长期记忆沉淀的 AI 助手工作台
description_en: Unified AI assistant workspace with chat, knowledge context, roles, recommended tasks, and long-term memory
icon: "AI"
category: knowledge
task_type: assistant_chat
required_entities: [workspace]
required_capabilities: [retrieve_context, grounded_qa, tool_use, long_term_memory]
entry_modes: [global]
status: active
required_model_types: [text_llm]
---
