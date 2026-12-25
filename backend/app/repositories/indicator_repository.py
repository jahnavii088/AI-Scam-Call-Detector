from .base import Repository


class IndicatorRepository(Repository):
    name = "scam_indicators"

    async def save(self, items, segments, session):
        by_id = {s.segment_id: s for s in segments}
        for i in items:
            segment = by_id[i.segment_id]
            if i.suspicious_phrase not in segment.text or (
                i.start_time,
                i.end_time,
            ) != (segment.start_time, segment.end_time):
                raise ValueError("Unattributed evidence")
        if items:
            await self.collection.insert_many([i.doc() for i in items], session=session)
