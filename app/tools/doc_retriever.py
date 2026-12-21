# -*- coding: utf-8 -*-
"""本地文档检索：段落分块 + BM25 关键词排序，无需外部向量服务。"""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.config import get_settings
from app.tools.base import BaseTool


class DocRetrieverArgs(BaseModel):
    """文档检索工具入参。"""

    query: str = Field(min_length=1, max_length=500, description="检索问题或关键词")
    top_k: Optional[int] = Field(default=None, ge=1, le=10, description="返回片段数")


class DocRetrieverTool(BaseTool):
    """检索本地 Markdown/TXT 知识库，并返回带来源的片段。"""

    name = "doc_retriever"
    description = "在本地知识库中检索与问题相关的资料；回答课程或资料事实前应先调用此工具。"
    args_model = DocRetrieverArgs
    _supported_suffixes = {".md", ".txt"}

    def __init__(self, base_dir: Optional[str] = None) -> None:
        self.base_dir = Path(base_dir) if base_dir else Path(get_settings().knowledge_base_dir)

    @staticmethod
    def _tokenise(text: str) -> List[str]:
        """中文使用单字/二元词，英文和数字使用完整单词，避免额外分词依赖。"""
        tokens: List[str] = []
        for han_text in re.findall(r"[\u4e00-\u9fff]+", text):
            tokens.extend(han_text)
            tokens.extend(han_text[i : i + 2] for i in range(len(han_text) - 1))
        tokens.extend(re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*|\d+(?:\.\d+)?", text.lower()))
        return tokens

    @classmethod
    def _chunk_text(cls, text: str, chunk_size: int = 600, overlap: int = 80) -> List[str]:
        chunks: List[str] = []
        for paragraph in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            if len(paragraph) <= chunk_size:
                chunks.append(paragraph)
                continue
            start = 0
            while start < len(paragraph):
                chunks.append(paragraph[start : start + chunk_size])
                if start + chunk_size >= len(paragraph):
                    break
                start += chunk_size - overlap
        return chunks

    def _load_chunks(self) -> List[Dict[str, Any]]:
        if not self.base_dir.is_dir():
            return []
        chunks = []
        for path in sorted(self.base_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in self._supported_suffixes:
                continue
            try:
                text = path.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError):
                continue
            for index, content in enumerate(self._chunk_text(text), start=1):
                chunks.append(
                    {
                        "source": path.relative_to(self.base_dir).as_posix(),
                        "chunk": index,
                        "content": content,
                        "tokens": self._tokenise(content),
                    }
                )
        return chunks

    @classmethod
    def _rank(cls, query: str, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not chunks:
            return []
        query_tokens = set(cls._tokenise(query))
        if not query_tokens:
            return []
        doc_freq = Counter()
        for chunk in chunks:
            doc_freq.update(set(chunk["tokens"]))
        average_length = sum(len(chunk["tokens"]) for chunk in chunks) / len(chunks)
        average_length = max(average_length, 1.0)
        total = len(chunks)
        ranked = []
        for chunk in chunks:
            frequencies = Counter(chunk["tokens"])
            length = len(frequencies) and len(chunk["tokens"])
            score = 0.0
            for token in query_tokens:
                frequency = frequencies.get(token, 0)
                if not frequency:
                    continue
                idf = math.log(1 + (total - doc_freq[token] + 0.5) / (doc_freq[token] + 0.5))
                denominator = frequency + 1.5 * (1 - 0.75 + 0.75 * length / average_length)
                score += idf * frequency * 2.5 / denominator
            if score > 0:
                ranked.append({**chunk, "score": score})
        return sorted(ranked, key=lambda item: item["score"], reverse=True)

    def run(self, **kwargs: Any) -> Any:
        query = str(kwargs["query"]).strip()
        top_k = kwargs.get("top_k") or get_settings().doc_retrieve_top_k
        chunks = self._load_chunks()
        if not chunks:
            return {"found": False, "message": "本地知识库为空或没有可读取的 Markdown/TXT 文档", "results": []}
        matches = self._rank(query, chunks)[:top_k]
        results = [
            {
                "source": item["source"],
                "chunk": item["chunk"],
                "content": item["content"],
                "score": round(item["score"], 4),
            }
            for item in matches
        ]
        if not results:
            return {"found": False, "message": "未检索到相关资料，不能据此确认答案", "results": []}
        return {"found": True, "query": query, "results": results}
