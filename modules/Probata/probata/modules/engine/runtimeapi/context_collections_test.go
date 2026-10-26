package runtimeapi

import (
	"context"
	"net/http"
	"strings"
	"testing"

	"github.com/Cursedpotential/probata/engine/caseidentity"
	"github.com/Cursedpotential/probata/engine/collectionreview"
)

type collectionAPIFixture struct {
	scope      collectionreview.Scope
	change     collectionreview.Change
	writes     int
	resolveErr error
}

func (s *collectionAPIFixture) Append(_ context.Context, scope collectionreview.Scope, c collectionreview.Change) (collectionreview.Snapshot, error) {
	s.scope = scope
	s.change = c
	s.writes++
	return collectionreview.Snapshot{CollectionID: "11111111-1111-4111-8111-111111111111", Revision: 1, Title: c.Title, Members: c.Members}, nil
}
func (s *collectionAPIFixture) Read(_ context.Context, scope collectionreview.Scope, id string, r collectionreview.Revision) (collectionreview.Snapshot, error) {
	s.scope = scope
	return collectionreview.Snapshot{CollectionID: id, Revision: r}, nil
}
func (s *collectionAPIFixture) RegisterResult(context.Context, collectionreview.Scope, collectionreview.ResultBinding) error {
	return nil
}
func (s *collectionAPIFixture) ResolveResult(context.Context, collectionreview.Scope, collectionreview.ResultSelection) (collectionreview.ResultBinding, error) {
	return collectionreview.ResultBinding{}, nil
}
func (s *collectionAPIFixture) ResolveMembers(_ context.Context, _ collectionreview.Scope, selected []collectionreview.Selection) ([]collectionreview.Member, error) {
	if s.resolveErr != nil {
		return nil, s.resolveErr
	}
	return []collectionreview.Member{{UnitID: selected[0].UnitID, UnitRevision: selected[0].UnitRevision, SourceRef: "verified-source", SourceVersionRef: "verified-version", SourceVersionID: "22222222-2222-4222-8222-222222222222"}}, nil
}
func (s *collectionAPIFixture) ReadScope(_ context.Context, mode caseidentity.Mode) (caseidentity.ScopeView, error) {
	return caseidentity.ScopeView{Mode: mode, Matter: caseidentity.ScopeMatter{ID: caseidentity.AuthoritativeMatterID}, CourtCase: caseidentity.ScopeCourtCase{ID: caseidentity.AuthoritativeCourtCaseID, MatterID: caseidentity.AuthoritativeMatterID}}, nil
}

// TestContextCollectionHTTPBoundary checks actor/case authority, exact revision strings and source resolution.
// Inputs: authenticated synthetic requests and injected source resolver. Outputs: response/write assertions.
// Effects: test HTTP calls only; PostgreSQL behavior is independently covered by the isolated integration test.
func TestContextCollectionHTTPBoundary(t *testing.T) {
	fixture := &collectionAPIFixture{}
	h, e := NewContextCollectionsHTTPHandler(fixture, fixture, fixture, serviceTokenPath(t))
	if e != nil {
		t.Fatal(e)
	}
	const path = "/reference-import/context/collections"
	valid := `{"title":"Review","expected_revision":"0","selections":[{"source_handle":"actor-owned-handle","unit_id":"registered-unit","unit_revision":"1"}]}`
	request := func(body string) *http.Request {
		r := newPreviewRequest(http.MethodPost, path, []byte(body))
		r.Header.Set("X-authentik-uid", "authenticated-owner")
		r.Header.Set("X-authentik-username", "owner")
		r.Header.Set("Idempotency-Key", "create-collection")
		return r
	}
	r := request(valid)
	out := servePreviewRequest(h.Routes(), r)
	if out.Code != 200 || fixture.writes != 1 || fixture.scope.ActorSubjectUID != "authenticated-owner" || fixture.scope.MatterID != caseidentity.AuthoritativeMatterID || fixture.change.Members[0].SourceRef != "verified-source" {
		t.Fatalf("authority: %d %s %+v", out.Code, out.Body, fixture)
	}
	for _, body := range []string{strings.Replace(valid, `"expected_revision":"0"`, `"expected_revision":0`, 1), strings.Replace(valid, `"expected_revision":"0"`, `"expected_revision":"00"`, 1), strings.Replace(valid, `"title":"Review"`, `"title":"Review","actor_subject_uid":"spoof"`, 1), strings.Replace(valid, `"title":"Review"`, `"title":"Review","matter_id":"spoof"`, 1)} {
		out = servePreviewRequest(h.Routes(), request(body))
		if out.Code != 422 || fixture.writes != 1 {
			t.Fatalf("bad request accepted: %d %s", out.Code, out.Body)
		}
	}
	r = request(valid)
	r.Header.Del("X-authentik-uid")
	if out = servePreviewRequest(h.Routes(), r); out.Code != 401 {
		t.Fatalf("missing actor %d", out.Code)
	}
	r = request(valid)
	r.Header.Set("X-Propria-Operating-Mode", "DEV")
	if out = servePreviewRequest(h.Routes(), r); out.Code != 409 || fixture.writes != 1 {
		t.Fatalf("DEV wrote: %d", out.Code)
	}
	r = request(valid)
	r.RemoteAddr = "203.0.113.9:4444"
	if out = servePreviewRequest(h.Routes(), r); out.Code != 401 {
		t.Fatalf("untrusted peer %d", out.Code)
	}
	fixture.resolveErr = collectionreview.ErrNotFound
	if out = servePreviewRequest(h.Routes(), request(valid)); out.Code != 404 || fixture.writes != 1 {
		t.Fatalf("unbound source wrote: %d", out.Code)
	}
	r = newPreviewRequest(http.MethodGet, path+"/11111111-1111-4111-8111-111111111111/revisions/9007199254740993", nil)
	r.Header.Set("X-authentik-uid", "authenticated-owner")
	r.Header.Set("X-authentik-username", "owner")
	if out = servePreviewRequest(h.Routes(), r); out.Code != 200 || !strings.Contains(out.Body.String(), `"revision":"9007199254740993"`) {
		t.Fatalf("large revision: %d %s", out.Code, out.Body)
	}
}
