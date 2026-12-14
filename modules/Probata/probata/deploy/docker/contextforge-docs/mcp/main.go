package main

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"log"
	"net/http"
	"net/url"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf8"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

const (
	referenceVersion = "1.1.0"
	referenceBase    = "https://ibm.github.io/mcp-context-forge/1.1.x/"
	indexMaxBytes    = 32 << 20
)

type section struct {
	Location string `json:"location"`
	Title    string `json:"title"`
	Text     string `json:"text"`
}

type index struct {
	origin  string
	client  *http.Client
	mu      sync.Mutex
	items   []section
	expires time.Time
}

func (idx *index) sections(ctx context.Context) ([]section, error) {
	idx.mu.Lock()
	defer idx.mu.Unlock()
	if time.Now().Before(idx.expires) {
		return idx.items, nil
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, idx.origin, nil)
	if err != nil {
		return nil, errors.New("documentation source request is invalid")
	}
	res, err := idx.client.Do(req)
	if err != nil {
		return nil, errors.New("documentation source is unavailable")
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return nil, errors.New("documentation source did not return the search index")
	}
	var result struct {
		Docs []section `json:"docs"`
	}
	if err := json.NewDecoder(io.LimitReader(res.Body, indexMaxBytes)).Decode(&result); err != nil || len(result.Docs) == 0 {
		return nil, errors.New("documentation search index is empty or invalid")
	}
	idx.items, idx.expires = result.Docs, time.Now().Add(3*time.Minute)
	return idx.items, nil
}

type result struct {
	Title    string `json:"title"`
	Location string `json:"location"`
	Source   string `json:"source"`
	Text     string `json:"text"`
	Version  string `json:"version"`
}

func describe(s section, length int) (result, bool) {
	location, err := url.Parse(s.Location)
	if err != nil || location.IsAbs() || location.Host != "" || strings.HasPrefix(s.Location, "/") {
		return result{}, false
	}
	base, _ := url.Parse(referenceBase)
	source := base.ResolveReference(location)
	if !strings.HasPrefix(source.Path, base.Path) {
		return result{}, false
	}
	text := []rune(strings.Join(strings.Fields(s.Text), " "))
	if len(text) > length {
		text = append(text[:length], '…')
	}
	return result{s.Title, s.Location, source.String(), string(text), referenceVersion}, true
}

type searchInput struct {
	Query string `json:"query" jsonschema:"Search terms for the version-matched IBM ContextForge documentation"`
	Limit int    `json:"limit,omitempty" jsonschema:"Maximum results from 1 to 10, defaults to 5"`
}

type searchOutput struct {
	Results []result `json:"results"`
}

type pageInput struct {
	Location string `json:"location" jsonschema:"Exact location returned by search, including its fragment"`
}

func main() {
	origin := os.Getenv("CONTEXTFORGE_DOCS_INDEX_URL")
	parsed, err := url.Parse(origin)
	if err != nil || parsed.Hostname() == "" || (parsed.Scheme != "http" && parsed.Scheme != "https") || parsed.User != nil {
		log.Fatal("CONTEXTFORGE_DOCS_INDEX_URL must be an HTTP or HTTPS URL")
	}
	cache := index{origin: origin, client: &http.Client{
		Timeout:       10 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}}
	server := mcp.NewServer(&mcp.Implementation{Name: "contextforge-docs", Version: referenceVersion}, nil)
	mcp.AddTool(server, &mcp.Tool{Name: "search", Description: "Search the IBM ContextForge v1.1.0 reference used by Propria. Returns exact section locations and source links."},
		func(ctx context.Context, _ *mcp.CallToolRequest, in searchInput) (*mcp.CallToolResult, searchOutput, error) {
			query := strings.ToLower(strings.Join(strings.Fields(in.Query), " "))
			if query == "" || utf8.RuneCountInString(query) > 240 || in.Limit < 0 || in.Limit > 10 {
				return nil, searchOutput{}, errors.New("provide a query of 1 to 240 characters and a limit of 1 to 10")
			}
			if in.Limit == 0 {
				in.Limit = 5
			}
			docs, err := cache.sections(ctx)
			if err != nil {
				return nil, searchOutput{}, err
			}
			type ranked struct {
				score int
				item  section
			}
			var matches []ranked
			terms := strings.Fields(query)
			for _, s := range docs {
				title, body := strings.ToLower(s.Title), strings.ToLower(s.Text)
				score := 0
				for _, term := range terms {
					if strings.Contains(title, term) {
						score += 3
					}
					if strings.Contains(body, term) {
						score++
					}
				}
				if strings.Contains(title, query) {
					score += 7
				}
				if strings.Contains(body, query) {
					score += 3
				}
				if score > 0 {
					matches = append(matches, ranked{score, s})
				}
			}
			sort.SliceStable(matches, func(i, j int) bool { return matches[i].score > matches[j].score })
			out := searchOutput{Results: make([]result, 0, in.Limit)}
			for _, m := range matches {
				if entry, ok := describe(m.item, 700); ok {
					out.Results = append(out.Results, entry)
				}
				if len(out.Results) == in.Limit {
					break
				}
			}
			return nil, out, nil
		})
	mcp.AddTool(server, &mcp.Tool{Name: "read_section", Description: "Read an exact section from the version-matched IBM ContextForge documentation."},
		func(ctx context.Context, _ *mcp.CallToolRequest, in pageInput) (*mcp.CallToolResult, result, error) {
			docs, err := cache.sections(ctx)
			if err != nil {
				return nil, result{}, err
			}
			for _, s := range docs {
				if s.Location == in.Location {
					if entry, ok := describe(s, 16000); ok {
						return nil, entry, nil
					}
				}
			}
			return nil, result{}, errors.New("no section matches that location")
		})
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return server }, &mcp.StreamableHTTPOptions{Stateless: true, JSONResponse: true})
	mux := http.NewServeMux()
	mux.Handle("/mcp", handler)
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(http.StatusNoContent) })
	listen := ":8080"
	if port := os.Getenv("PORT"); port != "" {
		number, err := strconv.Atoi(port)
		if err != nil || number < 1 || number > 65535 {
			log.Fatal("PORT must be a valid TCP port")
		}
		listen = "127.0.0.1:" + port
	}
	address := &http.Server{Addr: listen, Handler: mux, ReadHeaderTimeout: 5 * time.Second, IdleTimeout: 30 * time.Second}
	log.Fatal(address.ListenAndServe())
}
