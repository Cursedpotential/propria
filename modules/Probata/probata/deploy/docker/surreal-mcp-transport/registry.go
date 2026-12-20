package main

import (
	"encoding/json"
	"errors"
	"net/url"
	"os"
	"strings"
)

// Instance is one addressable SurrealDB target in the instance registry.
// Loaded at startup from SURREAL_INSTANCES_FILE or SURREAL_INSTANCES_JSON.
// Nothing here is hardcoded: ids, upstreams, namespaces and databases all
// come from runtime configuration.
type Instance struct {
	ID            string       `json:"id"`
	UpstreamURL   string       `json:"upstream_url"`
	DefaultNS     string       `json:"default_ns,omitempty"`
	DefaultDB     string       `json:"default_db,omitempty"`
	MemoryContext string       `json:"memory_context,omitempty"`
	Kind          InstanceKind `json:"kind"`
}

// InstanceKind classifies what an upstream instance serves.
type InstanceKind string

const (
	KindDatabase  InstanceKind = "database"
	KindMemory    InstanceKind = "memory"
	KindCloud     InstanceKind = "cloud"
	KindWorkspace InstanceKind = "workspace"
)

const (
	instancesFileEnv = "SURREAL_INSTANCES_FILE"
	instancesJSONEnv = "SURREAL_INSTANCES_JSON"
)

// Registry is the loaded set of addressable instances, indexed by id.
type Registry struct {
	byID map[string]*Instance
	list []*Instance
}

// Get returns the instance with the given id, or nil if not registered.
func (r *Registry) Get(id string) (*Instance, bool) {
	inst, ok := r.byID[id]
	return inst, ok
}

// List returns the instances in registry load order.
func (r *Registry) List() []*Instance {
	out := make([]*Instance, len(r.list))
	copy(out, r.list)
	return out
}

// IsMemoryKind reports whether this instance is an Agent Memory context.
func (inst *Instance) IsMemoryKind() bool {
	return inst.Kind == KindMemory
}

// IsDatabaseKind reports whether this instance serves a SurrealDB namespace
// and database (database, cloud or workspace).
func (inst *Instance) IsDatabaseKind() bool {
	return inst.Kind == KindDatabase || inst.Kind == KindCloud || inst.Kind == KindWorkspace
}

// Validate checks an instance entry before it joins the registry.
func (inst *Instance) Validate() error {
	if strings.TrimSpace(inst.ID) == "" {
		return errors.New("id required")
	}
	u, err := url.Parse(inst.UpstreamURL)
	if err != nil || u.Host == "" || u.User != nil || u.Scheme != "https" {
		return errors.New("upstream_url must be an HTTPS URL without embedded credentials")
	}
	switch inst.Kind {
	case KindDatabase, KindMemory, KindCloud, KindWorkspace:
	default:
		return errors.New("kind must be database, memory, cloud or workspace")
	}
	if inst.IsMemoryKind() && strings.TrimSpace(inst.MemoryContext) == "" {
		return errors.New("memory_context required for memory instance")
	}
	return nil
}

// LoadRegistry loads instances from SURREAL_INSTANCES_JSON (inline JSON array)
// or SURREAL_INSTANCES_FILE (path to a JSON file). The file takes precedence
// when both are set. Every entry must validate; the registry must be non-empty.
func LoadRegistry() (*Registry, error) {
	raw, err := loadInstancesRaw()
	if err != nil {
		return nil, err
	}
	var instances []Instance
	if err := json.Unmarshal(raw, &instances); err != nil {
		return nil, err
	}
	reg := &Registry{byID: make(map[string]*Instance, len(instances))}
	for i := range instances {
		inst := &instances[i]
		if err := inst.Validate(); err != nil {
			return nil, err
		}
		if _, dup := reg.byID[inst.ID]; dup {
			return nil, errors.New("duplicate instance id: " + inst.ID)
		}
		reg.byID[inst.ID] = inst
		reg.list = append(reg.list, inst)
	}
	if len(reg.list) == 0 {
		return nil, errors.New("instance registry is empty: configure at least one instance")
	}
	return reg, nil
}

func loadInstancesRaw() ([]byte, error) {
	if file := os.Getenv(instancesFileEnv); file != "" {
		data, err := os.ReadFile(file)
		if err != nil {
			return nil, err
		}
		return data, nil
	}
	if raw := os.Getenv(instancesJSONEnv); raw != "" {
		return []byte(raw), nil
	}
	return nil, errors.New("set SURREAL_INSTANCES_FILE or SURREAL_INSTANCES_JSON to load the instance registry")
}
