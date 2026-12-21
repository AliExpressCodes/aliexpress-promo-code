CREATE TABLE reports (
 offer TEXT NOT NULL,
 voter TEXT NOT NULL,
 worked INTEGER NOT NULL CHECK(worked IN (0,1)),
 reported_at TEXT NOT NULL,
 PRIMARY KEY (offer, voter)
);
