from typing import Dict, Any, List

from langchain.memory.chat_memory import BaseChatMemory
from langchain_core.language_models import BaseLanguageModel
from langchain_core.messages import get_buffer_string, HumanMessage, AIMessage, BaseMessage

from server.db.repository import filter_message


class ConversationBufferDBMemory(BaseChatMemory):
    conversation_id: str
    human_prefix: str = "Human"
    ai_prefix: str = "Assistant"
    llm: BaseLanguageModel
    memory_key: str = "history"
    max_token_limit: int = 2000
    message_limit: int = 10
    chat_type: str

    async def buffer(self) -> List[BaseMessage]:
        """String buffer of memory."""
        # fetch limited messages desc, and return reversed

        messages = await filter_message(conversation_id=self.conversation_id, limit=self.message_limit,
                                        chat_type=self.chat_type)
        # 返回的记录按时间倒序，转为正序
        messages = list(reversed(messages))

        chat_messages: List[BaseMessage] = []
        for message in messages:
            chat_messages.append(HumanMessage(content=message.query))
            chat_messages.append(AIMessage(content=message.response))

        if not chat_messages:
            return []

        # prune the chat message if it exceeds the max token limit
        curr_buffer_length = self.llm.get_num_tokens(get_buffer_string(chat_messages))
        if curr_buffer_length > self.max_token_limit:
            pruned_memory = []
            while curr_buffer_length > self.max_token_limit and chat_messages:
                pruned_memory.append(chat_messages.pop(0))
                curr_buffer_length = self.llm.get_num_tokens(get_buffer_string(chat_messages))

        return chat_messages

    @property
    def memory_variables(self) -> List[str]:
        """Will always return list of memory variables.

        :meta private:
        """
        return [self.memory_key]

    def load_memory_variables(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Return key-value pairs given the text input to the chain."""

        return {}

    # https://api.python.langchain.com/en/v0.1/_modules/langchain_core/memory.html#BaseMemory.aclear
    async def aload_memory_variables(self, inputs: Dict[str, Any]) -> Dict[str, Any]:

        buffer = await self.buffer()

        if getattr(self, 'return_messages', False):
            final_buffer = buffer
        else:
            final_buffer = get_buffer_string(
                buffer,
                human_prefix=self.human_prefix,
                ai_prefix=self.ai_prefix,
            )
        return {self.memory_key: final_buffer}

    def save_context(self, inputs: Dict[str, Any], outputs: Dict[str, str]) -> None:
        """Nothing should be saved or changed"""
        pass

    def _get_input_output(self, inputs: Dict[str, Any], outputs: Dict[str, str]) -> tuple:
        """Override to handle multiple input keys.
        
        Since we don't save context through memory (we use callback handlers),
        we just return empty strings to avoid errors.
        """
        # Extract the first output value as a simple string representation
        output_str = ""
        if outputs:
            output_str = str(list(outputs.values())[0]) if outputs.values() else ""
        
        # For inputs with multiple keys, we'll just use the question key if it exists,
        # otherwise the first key
        input_str = ""
        if "question" in inputs:
            input_str = str(inputs["question"])
        elif inputs:
            input_str = str(list(inputs.values())[0])
        
        return input_str, output_str
    
    async def asave_context(self, inputs: Dict[str, Any], outputs: Dict[str, str]) -> None:
        """Nothing should be saved or changed (async version)"""
        pass

    def clear(self) -> None:
        """Nothing to clear, got a memory like a vault."""
        pass
