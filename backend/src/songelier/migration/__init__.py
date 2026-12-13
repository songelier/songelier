"""Migration: an Admin moves a whole music collection in from their computer
(ADR-0010).

The page on that computer looks through the folder and reads the songs' tags
(frontend/src/migrate), and sends what it finds here in small portions, so
that a closed page loses nothing. The plan is made here (`plan.py`), and shown to
the Admin (`review.py`). Then the music is sent (`sending.py`), each Album is put
in its place when it is whole (`placing.py`), and a report stays (`report.py`).
"""
