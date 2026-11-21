"""Where the media stage leaves its files, for the two stages on either side of them.

The media stage writes them under the job's storage prefix; the Detector reads them. Keys in the index are
relative to that prefix (media spec input, "Output").
"""

INDEX_KEY = "media/media_index.json"
