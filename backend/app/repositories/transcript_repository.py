from bson import BSON

from ..models.transcript import Transcript
from .base import Repository


class TranscriptRepository(Repository):
    name = "transcripts"

    async def save(
        self,
        user,
        analysis,
        language,
        segments,
        metadata,
        session,
        limit=6 * 1024 * 1024,
    ):
        groups = [[]]
        size = 0
        for seg in segments:
            length = len(BSON.encode(seg.doc())) + len(seg.text.encode()) + 32
            if length > limit:
                raise ValueError("Oversized segment")
            if size + length > limit:
                groups.append([])
                size = 0
            groups[-1].append(seg)
            size += length
        for part, group in enumerate(groups):
            piece = Transcript(
                user_id=user,
                analysis_id=None if part else analysis,
                parent_analysis_id=analysis if part else None,
                part=part,
                language=language,
                segments=group,
                full_transcript=" ".join(s.text for s in group),
                quality_metadata=metadata if not part else {},
            )
            await self.add(piece, session)

    async def read(self, user, analysis):
        cursor = self.collection.find(
            {
                "user_id": user,
                "$or": [{"analysis_id": analysis}, {"parent_analysis_id": analysis}],
            }
        ).sort("part", 1)
        return [Transcript.model_validate(doc) async for doc in cursor]
