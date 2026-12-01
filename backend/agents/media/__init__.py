"""The media stage: frames, label crops and an OCR table from the uploaded video (media spec input).

run.py is the stage; selection.py, geometry.py and index.py hold its rules and import neither Django nor
OpenCV; video.py wraps ffmpeg and OpenCV, ocr.py wraps RapidOCR.
"""
