package plg_gateway_seafile_s3

import (
	"errors"
	"io"
	"net/http"
	"net/url"
	"os"
	"strconv"
	"strings"
)

// VerifySource probes one named source through the live gateway without printing the pin.
func (c Profile) VerifySource(name string) error {
	b, err := c.connect()
	if err != nil {
		return err
	}
	d, ok := b.(*driveRoot)
	if !ok || !validPath(name) || strings.Contains(name, "/") {
		return errors.New("expected a Drive filename")
	}
	list, err := d.Client.Files.List().Q("trashed = false and name = " + quote(name)).
		Fields("files(id,name,parents,headRevisionId,sha256Checksum,size)").Do()
	if err != nil {
		return err
	}
	for _, f := range list.Files {
		if len(f.Parents) != 1 || f.HeadRevisionId == "" || f.Sha256Checksum == "" || f.Size == 0 {
			continue
		}
		key := url.PathEscape(name)
		id := f.Parents[0]
		for id != d.source.Id {
			parent, err := d.Client.Files.Get(id).Fields("name,parents,trashed").Do()
			if err != nil || len(parent.Parents) != 1 || parent.Trashed {
				break
			}
			key = url.PathEscape(parent.Name) + "/" + key
			id = parent.Parents[0]
		}
		if id != d.source.Id {
			continue
		}
		endpoint := strings.TrimRight(os.Getenv("PROPRIA_FILESTASH_ORIGIN"), "/") + "/source/" + c.Bucket + "/" + key
		req, err := http.NewRequest(http.MethodGet, endpoint, nil)
		if err != nil {
			return err
		}
		req.SetBasicAuth(os.Getenv("FILESTASH_SEAFILE_S3_ACCESS_KEY_ID"), os.Getenv("FILESTASH_SEAFILE_S3_SECRET_ACCESS_KEY"))
		req.Header.Set(sourceVersion, f.Id+":"+f.HeadRevisionId)
		req.Header.Set("X-Propria-SHA256", f.Sha256Checksum)
		req.Header.Set("Range", "bytes=0-0")
		res, err := http.DefaultClient.Do(req)
		if err != nil {
			return err
		}
		defer res.Body.Close()
		if res.StatusCode != http.StatusPartialContent || res.Header.Get(sourceVersion) != req.Header.Get(sourceVersion) ||
			res.Header.Get("X-Propria-SHA256") != f.Sha256Checksum ||
			res.Header.Get("Content-Range") != "bytes 0-0/"+strconv.FormatInt(f.Size, 10) {
			return errors.New("revision response mismatch")
		}
		n, err := io.Copy(io.Discard, res.Body)
		if err != nil || n != 1 {
			return errors.New("revision length mismatch")
		}
		return nil
	}
	return os.ErrNotExist
}
