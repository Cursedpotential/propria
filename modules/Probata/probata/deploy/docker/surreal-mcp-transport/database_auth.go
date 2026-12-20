package main

import (
	"context"
	"crypto/sha256"
	"crypto/tls"
	"encoding/base64"
	"encoding/json"
	"errors"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"

	"github.com/coder/websocket"
	"github.com/coder/websocket/wsjson"
)

var errInvalidDatabaseCredential = errors.New("invalid database credential")

type databaseAuthorization struct {
	rpcURL    string
	namespace string
	database  string

	mu         sync.Mutex
	credential [sha256.Size]byte
	bearer     string
	expires    time.Time
}

// Earth accepts a database Editor's RPC sign-in token at its native MCP endpoint.
// Keep the short-lived token in memory and bind it to the exact incoming credential.
func (a *databaseAuthorization) exchange(ctx context.Context, encoded string) (string, error) {
	login, err := base64.StdEncoding.DecodeString(encoded)
	if err != nil {
		return "", errInvalidDatabaseCredential
	}
	username, password, ok := strings.Cut(string(login), ":")
	if !ok || username == "" || password == "" {
		return "", errInvalidDatabaseCredential
	}

	key := sha256.Sum256(login)
	a.mu.Lock()
	defer a.mu.Unlock()
	if a.credential == key && a.bearer != "" && time.Until(a.expires) > 30*time.Second {
		return a.bearer, nil
	}

	token, err := a.signIn(ctx, username, password)
	if err != nil {
		return "", err
	}
	expiry, err := tokenExpiry(token)
	if err != nil {
		return "", err
	}
	a.credential = key
	a.bearer = "Bearer " + token
	a.expires = expiry
	return a.bearer, nil
}

func (a *databaseAuthorization) signIn(ctx context.Context, username, password string) (string, error) {
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	conn, _, err := websocket.Dial(ctx, a.rpcURL, &websocket.DialOptions{
		Subprotocols: []string{"json"},
		HTTPClient: &http.Client{
			CheckRedirect: func(*http.Request, []*http.Request) error {
				return http.ErrUseLastResponse
			},
			Transport: &http.Transport{
				TLSClientConfig: &tls.Config{
					// Test-only hook: unit tests dial a local httptest TLSServer
					// whose self-signed certificate cannot chain to system roots.
					InsecureSkipVerify: os.Getenv("SURREAL_MCP_TRANSPORT_TEST_INSECURE") != "",
				},
			},
		},
	})
	if err != nil {
		return "", err
	}
	defer conn.CloseNow()

	request := struct {
		ID     int                 `json:"id"`
		Method string              `json:"method"`
		Params []map[string]string `json:"params"`
	}{
		ID: 1, Method: "signin",
		Params: []map[string]string{{
			"NS": a.namespace, "DB": a.database, "user": username, "pass": password,
		}},
	}
	if err := wsjson.Write(ctx, conn, request); err != nil {
		return "", err
	}
	var reply struct {
		ID     int             `json:"id"`
		Result string          `json:"result"`
		Error  json.RawMessage `json:"error"`
	}
	if err := wsjson.Read(ctx, conn, &reply); err != nil {
		return "", err
	}
	if reply.ID != request.ID || len(reply.Error) != 0 || reply.Result == "" {
		return "", errInvalidDatabaseCredential
	}
	return reply.Result, nil
}

// The vendor validates the JWT. This expiry is used only for cache refresh.
func tokenExpiry(token string) (time.Time, error) {
	parts := strings.Split(token, ".")
	if len(parts) != 3 {
		return time.Time{}, errors.New("unexpected database token format")
	}
	payload, err := base64.RawURLEncoding.DecodeString(parts[1])
	if err != nil {
		return time.Time{}, err
	}
	var claims struct {
		Expires int64 `json:"exp"`
	}
	if err := json.Unmarshal(payload, &claims); err != nil {
		return time.Time{}, err
	}
	expiry := time.Unix(claims.Expires, 0)
	if !expiry.After(time.Now()) {
		return time.Time{}, errors.New("database token is expired")
	}
	return expiry, nil
}
