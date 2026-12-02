package internal

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"strings"
)

// stageRaw creates a private, durable SQLite journal for the selected SBV rows.
func stageRaw(path string) (*sql.DB, *sql.Tx, error) {
	db, err := sql.Open("sqlite3", path)
	if err != nil {
		return nil, nil, err
	}
	db.SetMaxOpenConns(1)
	if _, err = db.Exec(`PRAGMA synchronous = FULL;
		CREATE TABLE staged_row (
			ordinal INTEGER PRIMARY KEY,
			target_table TEXT NOT NULL,
			row_data BLOB NOT NULL,
			file_path TEXT NOT NULL,
			bucket_key TEXT NOT NULL
		);`); err != nil {
		db.Close()
		return nil, nil, err
	}
	tx, err := db.Begin()
	if err != nil {
		db.Close()
		return nil, nil, err
	}
	return db, tx, nil
}

func (s *surrealSink) stageRow(table string, row []byte, path, key string) error {
	_, err := s.stage.Exec(
		"INSERT INTO staged_row (target_table, row_data, file_path, bucket_key) VALUES (?, ?, ?, ?)",
		table, row, path, key,
	)
	if err == nil {
		s.counts[table]++
	}
	return err
}

func (s *surrealSink) add(table string, row map[string]interface{}) error {
	b, err := json.Marshal(row)
	if err != nil {
		return err
	}
	return s.stageRow(table, b, "", "")
}

// publishRaw reopens the committed SQLite file and copies it in bounded batches.
func (w *surrealWriter) publishRaw(path, bucket string, counts map[string]int) error {
	u := url.URL{Scheme: "file", Path: path, RawQuery: "mode=ro"}
	db, err := sql.Open("sqlite3", u.String())
	if err != nil {
		return err
	}
	defer db.Close()
	rows, err := db.Query("SELECT target_table, row_data, file_path, bucket_key FROM staged_row ORDER BY ordinal")
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var table, path, key string
		var row []byte
		if err := rows.Scan(&table, &row, &path, &key); err != nil {
			return err
		}
		if path != "" {
			if err := w.publishAttachment(bucket, key, path); err != nil {
				return fmt.Errorf("publish attachment %q: %w", key, err)
			}
		}
		if err := w.addRaw(table, row); err != nil {
			return err
		}
	}
	if err := rows.Err(); err != nil {
		return err
	}
	if err := w.flushAll(); err != nil {
		return err
	}
	for table, count := range counts {
		q := fmt.Sprintf("IF ((SELECT VALUE count() FROM %s GROUP ALL)[0] ?? 0) != %d { THROW %q };",
			table, count, "Published row count differs from SQLite: "+table)
		if err := w.exec(q); err != nil {
			return err
		}
	}
	return nil
}

func (w *surrealWriter) publishAttachment(bucket, key, path string) error {
	file, err := os.Open(path)
	if err != nil {
		return err
	}
	defer file.Close()
	info, err := file.Stat()
	if err != nil {
		return err
	}
	endpoint, err := url.Parse(w.t.URL)
	if err != nil {
		return err
	}
	endpoint.Path = "/ns/" + w.t.Namespace + "/db/" + w.t.Database + "/bucket/" + bucket + "/" + strings.TrimLeft(key, "/")
	req, err := http.NewRequest(http.MethodPut, endpoint.String(), file)
	if err != nil {
		return err
	}
	req.ContentLength = info.Size()
	req.SetBasicAuth(w.t.User, w.t.Pass)
	req.Header.Set("Content-Type", "application/octet-stream")
	res, err := w.client.Do(req)
	if err != nil {
		return err
	}
	res.Body.Close()
	if res.StatusCode != http.StatusCreated {
		return fmt.Errorf("native bucket PUT returned HTTP %d", res.StatusCode)
	}
	ptr := fmt.Sprintf(`f"%s:/%s"`, bucket, key)
	return w.exec(fmt.Sprintf("IF (((file::head(%s)).size) ?? -1) != %d { THROW 'Published attachment size differs from SQLite staging' };",
		ptr, info.Size()))
}

// sealRaw verifies the source stream ended cleanly before committing the stage.
func sealRaw(r io.Reader, tx *sql.Tx) error {
	if _, err := io.Copy(io.Discard, r); err != nil {
		return fmt.Errorf("finish source read: %w", err)
	}
	return tx.Commit()
}
