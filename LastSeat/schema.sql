-- One run models a separate performance with a single available seat, E12.
CREATE TABLE IF NOT EXISTS shows (
  id uuid PRIMARY KEY,
  phase text NOT NULL DEFAULT 'ready' CHECK (phase IN ('ready','running','open')),
  holder int,
  deadline timestamptz,
  CHECK ((holder IS NULL) = (deadline IS NULL))
);
CREATE TABLE IF NOT EXISTS requests (
  seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  show_id uuid REFERENCES shows NOT NULL,
  buyer int NOT NULL CHECK (buyer BETWEEN 1 AND 1000),
  expired boolean NOT NULL DEFAULT false,
  UNIQUE(show_id, buyer)
);
CREATE INDEX IF NOT EXISTS fifo ON requests(show_id,seq) WHERE NOT expired;
CREATE TABLE IF NOT EXISTS charges (
  show_id uuid PRIMARY KEY,
  buyer int NOT NULL,
  receipt uuid NOT NULL UNIQUE,
  cents int NOT NULL CHECK (cents=8500),
  UNIQUE(show_id,buyer),
  FOREIGN KEY(show_id,buyer) REFERENCES requests(show_id,buyer)
);
CREATE TABLE IF NOT EXISTS tickets (
  show_id uuid PRIMARY KEY,
  buyer int NOT NULL,
  FOREIGN KEY(show_id,buyer) REFERENCES charges(show_id,buyer)
);
CREATE TABLE IF NOT EXISTS audit (
  seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  show_id uuid REFERENCES shows NOT NULL,
  moment timestamptz DEFAULT clock_timestamp(),
  event text NOT NULL,
  buyer int
);
