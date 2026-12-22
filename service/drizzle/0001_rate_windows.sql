CREATE TABLE rate_windows (
  minute INTEGER NOT NULL,
  bucket TEXT NOT NULL,
  hits INTEGER NOT NULL CHECK(hits > 0),
  PRIMARY KEY (minute, bucket)
) WITHOUT ROWID;
