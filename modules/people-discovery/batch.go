package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/csv"
	"encoding/json"
	"errors"
	"fmt"
	"image"
	_ "image/jpeg"
	_ "image/png"
	"io"
	"io/fs"
	"os"
	"path"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"unicode/utf8"

	"github.com/tmc/langchaingo/agents"
	"github.com/tmc/langchaingo/chains"
	"github.com/tmc/langchaingo/documentloaders"
	"github.com/tmc/langchaingo/schema"
	"github.com/tmc/langchaingo/tools"
)

// ErrBatchUnchanged tells the batch that the sink already has this path and version.
var ErrBatchUnchanged = errors.New("source version already ingested")

const maxBatchDecodeBytes int64 = 128 << 20

type LoadedSource struct {
	Path       string       `json:"path"`
	SHA256     string       `json:"sha256"`
	Size       int64        `json:"size"`
	Loader     string       `json:"loader"`
	Pages      []LoadedPage `json:"pages"`
	Width      int          `json:"width,omitempty"`
	Height     int          `json:"height,omitempty"`
	CSVHeaders []string     `json:"csv_headers,omitempty"`
}

type LoadedPage struct {
	Ordinal int    `json:"ordinal"`
	Text    string `json:"text"`
	Locator string `json:"locator"`
}

type BatchResult struct {
	Files []BatchFileResult `json:"files"`
}

type BatchFileResult struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256,omitempty"`
	Status string `json:"status"`
	Error  string `json:"error,omitempty"`
}

func runBatch(ctx context.Context, root string, paths []string, sink func(context.Context, LoadedSource) error) (BatchResult, error) {
	result := BatchResult{Files: []BatchFileResult{}}
	if root == "" || len(paths) == 0 || sink == nil {
		return result, errors.New("a configured source root, explicit selections and a source sink are required")
	}
	sourceRoot, err := os.OpenRoot(root)
	if err != nil {
		return result, errors.New("configured source root is unavailable")
	}
	defer sourceRoot.Close()
	return runBatchRoot(ctx, sourceRoot, paths, sink)
}

func runBatchRoot(ctx context.Context, sourceRoot *os.Root, paths []string, sink func(context.Context, LoadedSource) error) (BatchResult, error) {
	result := BatchResult{Files: []BatchFileResult{}}
	selected, failures := selectBatchFiles(ctx, sourceRoot, paths)
	result.Files = append(result.Files, failures...)
	if err := ctx.Err(); err != nil {
		return result, err
	}
	tool := &batchIngestTool{root: sourceRoot, files: selected, sink: sink, result: &result}
	agent := batchLoadAgent{tool: tool}
	executor := agents.NewExecutor(agent, agents.WithMaxIterations(len(selected)+1))
	_, err := executor.Call(ctx, map[string]any{})
	return result, err
}

func selectBatchFiles(ctx context.Context, root *os.Root, paths []string) ([]string, []BatchFileResult) {
	selected := make(map[string]bool)
	failures := []BatchFileResult{}
	fail := func(relative, message string) {
		failures = append(failures, BatchFileResult{Path: relative, Status: "failed", Error: message})
	}
	for _, selection := range paths {
		if ctx.Err() != nil {
			break
		}
		name := filepath.ToSlash(selection)
		if !filepath.IsLocal(selection) || !fs.ValidPath(name) || strings.ContainsAny(name, "\\:") {
			fail("", "selection must be a relative path within the configured source root")
			continue
		}
		if err := checkBatchPath(root, name); err != nil {
			fail(name, err.Error())
			continue
		}
		_ = fs.WalkDir(root.FS(), name, func(relative string, entry fs.DirEntry, walkErr error) error {
			if err := ctx.Err(); err != nil {
				return err
			}
			if walkErr != nil {
				fail(relative, "could not list selected source")
				return nil
			}
			if entry.IsDir() {
				return nil
			}
			if !entry.Type().IsRegular() {
				fail(relative, "source must be a regular file; symbolic links are excluded")
				return nil
			}
			selected[relative] = true
			return nil
		})
	}
	files := make([]string, 0, len(selected))
	for relative := range selected {
		files = append(files, relative)
	}
	slices.Sort(files)
	return files, failures
}

func checkBatchPath(root *os.Root, relative string) error {
	for current := relative; current != "."; current = path.Dir(current) {
		info, err := root.Lstat(filepath.FromSlash(current))
		if err != nil {
			return errors.New("selected source is unavailable")
		}
		if info.Mode()&os.ModeSymlink != 0 || !(info.Mode().IsRegular() || info.IsDir()) {
			return errors.New("source must be a regular file or directory; symbolic links are excluded")
		}
	}
	return nil
}

// The plan advances through the operator's fixed selections. The executor sees
// selection indices and outcome codes, while loaded material goes to the sink.
type batchLoadAgent struct {
	tool *batchIngestTool
}

func (a batchLoadAgent) GetInputKeys() []string   { return nil }
func (a batchLoadAgent) GetOutputKeys() []string  { return []string{"output"} }
func (a batchLoadAgent) GetTools() []tools.Tool   { return []tools.Tool{a.tool} }
func (a batchLoadAgent) Plan(ctx context.Context, steps []schema.AgentStep, _ map[string]string, _ ...chains.ChainCallOption) ([]schema.AgentAction, *schema.AgentFinish, error) {
	if err := ctx.Err(); err != nil {
		return nil, nil, err
	}
	if len(steps) == len(a.tool.files) {
		return nil, &schema.AgentFinish{ReturnValues: map[string]any{"output": "complete"}}, nil
	}
	return []schema.AgentAction{{Tool: a.tool.Name(), ToolInput: strconv.Itoa(len(steps))}}, nil, nil
}

type batchIngestTool struct {
	root   *os.Root
	files  []string
	sink   func(context.Context, LoadedSource) error
	result *BatchResult
}

func (*batchIngestTool) Name() string        { return "ingest_selected_document" }
func (*batchIngestTool) Description() string { return "Load one operator-selected local source by its batch index." }

func (t *batchIngestTool) Call(ctx context.Context, input string) (string, error) {
	index, err := strconv.Atoi(input)
	if err != nil || index < 0 || index >= len(t.files) {
		return "", errors.New("invalid source selection index")
	}
	relative := t.files[index]
	source, err := loadBatchFile(ctx, t.root, relative)
	record := BatchFileResult{Path: relative, SHA256: source.SHA256, Status: "ingested"}
	if err != nil {
		record.Status, record.Error = "failed", err.Error()
	} else if err := ctx.Err(); err != nil {
		return "", err
	} else if err := t.sink(ctx, source); errors.Is(err, ErrBatchUnchanged) {
		record.Status = "unchanged"
	} else if err != nil {
		record.Status, record.Error = "failed", "could not save loaded source"
	}
	t.result.Files = append(t.result.Files, record)
	return record.Status, nil
}

func loadBatchFile(ctx context.Context, root *os.Root, relative string) (source LoadedSource, err error) {
	source.Path = relative
	if err := checkBatchPath(root, relative); err != nil {
		return source, err
	}
	file, err := root.Open(filepath.FromSlash(relative))
	if err != nil {
		return source, errors.New("could not open selected file")
	}
	defer file.Close()
	info, err := file.Stat()
	if err != nil || !info.Mode().IsRegular() {
		return source, errors.New("selected source is not a readable regular file")
	}
	source.Size = info.Size()
	if source.Size > maxBatchDecodeBytes {
		return source, errors.New("source exceeds the 128 MiB decode limit")
	}
	ext := strings.ToLower(path.Ext(relative))
	if !supportsBatchExtension(ext) {
		return source, errors.New("unsupported document format")
	}
	// Limit the read to the observed length so growth cannot allocate beyond
	// the decoder limit. Read the extra byte separately to detect that growth.
	data := make([]byte, source.Size)
	_, err = io.ReadFull(file, data)
	if err != nil {
		return source, errors.New("could not read selected file")
	}
	var extra [1]byte
	count, finalReadErr := file.Read(extra[:])
	finalInfo, statErr := file.Stat()
	if statErr != nil || finalReadErr != io.EOF || count != 0 || int64(len(data)) != source.Size || !sameBatchFile(info, finalInfo) {
		return source, errors.New("source changed or could not be read completely")
	}
	source.SHA256 = fmt.Sprintf("%x", sha256.Sum256(data))
	if len(data) == 0 {
		return source, errors.New("empty file")
	}
	if err := ctx.Err(); err != nil {
		return source, err
	}
	err = decodeBatchSource(ctx, &source, ext, data)
	return source, err
}

func supportsBatchExtension(ext string) bool {
	switch ext {
	case ".txt", ".md", ".markdown", ".pdf", ".html", ".htm", ".csv", ".png", ".jpg", ".jpeg":
		return true
	default:
		return false
	}
}

func sameBatchFile(first, second fs.FileInfo) bool {
	return os.SameFile(first, second) && first.Size() == second.Size() && first.ModTime().Equal(second.ModTime())
}

func decodeBatchSource(ctx context.Context, source *LoadedSource, ext string, data []byte) (err error) {
	// A malformed document may panic inside an upstream decoder. A failed
	// selection should leave other, independently selected files runnable.
	defer func() {
		if recover() != nil {
			err = errors.New("document decoder failed")
		}
	}()
	reader := bytes.NewReader(data)
	var loader documentloaders.Loader
	switch ext {
	case ".pdf":
		if !bytes.Contains(data[:min(len(data), 1024)], []byte("%PDF-")) {
			if json.Valid(bytes.TrimPrefix(data, []byte{0xef, 0xbb, 0xbf})) {
				return errors.New("file has a .pdf extension but contains a JSON response; download the original PDF again")
			}
			return errors.New("file has a .pdf extension but no PDF header; verify the source file")
		}
		source.Loader, loader = "pdf", documentloaders.NewPDF(reader, source.Size)
	case ".png", ".jpg", ".jpeg":
		config, format, decodeErr := image.DecodeConfig(reader)
		want := "jpeg"
		if ext == ".png" {
			want = "png"
		}
		if decodeErr != nil || format != want || config.Width < 1 || config.Height < 1 {
			return errors.New("unreadable image header or file extension mismatch")
		}
		source.Loader, source.Width, source.Height = format, config.Width, config.Height
		source.Pages = []LoadedPage{{Ordinal: 1, Locator: "image:1"}}
		return nil
	default:
		if !utf8.Valid(data) || bytes.IndexByte(data, 0) >= 0 {
			return errors.New("document text is not readable UTF-8")
		}
		reader.Reset(bytes.TrimPrefix(data, []byte{0xef, 0xbb, 0xbf}))
		switch ext {
		case ".csv":
			source.Loader = "csv"
			headers, ragged, csvErr := inspectBatchCSV(ctx, csv.NewReader(reader))
			if csvErr != nil {
				return csvErr
			}
			source.CSVHeaders = headers
			if ragged {
				return decodeRaggedBatchCSV(ctx, source, data)
			}
			_, _ = reader.Seek(0, io.SeekStart)
			loader = documentloaders.NewCSV(reader)
		case ".html", ".htm":
			source.Loader, loader = "html", documentloaders.NewHTML(reader)
		default:
			source.Loader, loader = "text", documentloaders.NewText(reader)
		}
	}

	docs, err := loader.Load(ctx)
	if err != nil {
		return fmt.Errorf("%s loader could not read selected file", source.Loader)
	}
	hasText := false
	source.Pages = make([]LoadedPage, 0, len(docs))
	for i, doc := range docs {
		ordinal := i + 1
		locator := "document:1"
		switch source.Loader {
		case "pdf":
			locator = fmt.Sprintf("page:%d", ordinal)
		case "csv":
			locator = fmt.Sprintf("row:%d", ordinal)
		}
		source.Pages = append(source.Pages, LoadedPage{Ordinal: ordinal, Text: doc.PageContent, Locator: locator})
		hasText = hasText || strings.TrimSpace(doc.PageContent) != ""
	}
	if !hasText {
		switch source.Loader {
		case "pdf":
			return errors.New("PDF has no extractable text; scanned pages may require OCR")
		case "csv":
			return errors.New("CSV has a header but no records")
		default:
			return errors.New("document has no readable text")
		}
	}
	return nil
}

func inspectBatchCSV(ctx context.Context, reader *csv.Reader) (headers []string, ragged bool, err error) {
	reader.FieldsPerRecord = -1
	headers, err = reader.Read()
	if err == io.EOF {
		return nil, false, errors.New("CSV does not have a readable header")
	}
	if err != nil {
		return nil, false, batchCSVError(err)
	}
	for {
		if err := ctx.Err(); err != nil {
			return nil, false, err
		}
		row, err := reader.Read()
		if err == io.EOF {
			return headers, false, nil
		}
		if err != nil {
			return nil, false, batchCSVError(err)
		}
		if len(row) != len(headers) {
			return headers, true, nil
		}
	}
}

func batchCSVError(err error) error {
	var parseErr *csv.ParseError
	if errors.As(err, &parseErr) {
		return fmt.Errorf("CSV quoting or delimiter error at line %d, byte column %d", parseErr.Line, parseErr.Column)
	}
	return errors.New("CSV records could not be read")
}

// Preserve the original text and exact coordinates of each nonblank logical
// record in a ragged CSV. Keep the existing LangChain rendering for rectangular
// files because already-ingested rows and their notes are pinned and immutable.
func decodeRaggedBatchCSV(ctx context.Context, source *LoadedSource, original []byte) error {
	data := bytes.TrimPrefix(original, []byte{0xef, 0xbb, 0xbf})
	bomSize := int64(len(original) - len(data))
	reader := csv.NewReader(bytes.NewReader(data))
	reader.FieldsPerRecord = -1
	if _, err := reader.Read(); err != nil {
		return batchCSVError(err)
	}

	var pages []LoadedPage
	for {
		if err := ctx.Err(); err != nil {
			return err
		}
		start := reader.InputOffset()
		row, err := reader.Read()
		if err == io.EOF {
			break
		}
		if err != nil {
			return batchCSVError(err)
		}

		end := reader.InputOffset()
		record := data[start:end]
		// The CSV reader skips unquoted blank lines. The original retains
		// those separators, and each record's coordinates start after them.
		for bytes.HasPrefix(record, []byte{'\n'}) || bytes.HasPrefix(record, []byte{'\r', '\n'}) {
			skipped := bytes.IndexByte(record, '\n') + 1
			start += int64(skipped)
			record = record[skipped:]
		}
		firstLine, _ := reader.FieldPos(0)
		if bytes.HasSuffix(record, []byte{'\n'}) {
			record = record[:len(record)-1]
			if bytes.HasSuffix(record, []byte{'\r'}) {
				record = record[:len(record)-1]
			}
		}
		lastLine := firstLine + bytes.Count(record, []byte{'\n'})
		ordinal := len(pages) + 1
		locator := fmt.Sprintf("row:%d;lines:%d-%d;bytes:[%d,%d);fields:%d",
			ordinal, firstLine, lastLine, start+bomSize, end+bomSize, len(row))
		pages = append(pages, LoadedPage{Ordinal: ordinal, Text: string(record), Locator: locator})
	}
	source.Pages = pages
	return nil
}
