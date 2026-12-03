package internal

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"strings"
)

func (s *surrealSink) stageRow(table string, row []byte) error {
	kind := strings.TrimPrefix(strings.TrimPrefix(table, s.runID), "_")
	if kind == "" {
		kind = "messages"
	}
	_, err := s.stage.Exec("INSERT INTO cache_row (thread_key, msg_no, kind, row_data) VALUES (?, ?, ?, ?)",
		s.curKey, s.idx, kind, row)
	return err
}

func (s *surrealSink) add(table string, row map[string]interface{}) error {
	b, err := json.Marshal(row)
	if err != nil {
		return err
	}
	return s.stageRow(table, b)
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
