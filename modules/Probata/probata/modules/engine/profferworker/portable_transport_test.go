package profferworker

import (
	"reflect"
	"sort"
	"testing"

	"github.com/Cursedpotential/probata/engine/derive/smsthreads"
	"github.com/Cursedpotential/probata/engine/extraction/portabletransport"
)

// TestPortableTransportConfigurationAndRegistration verifies explicit opt-in and native client reuse.
// Inputs: absent/partial/invalid/valid config; outputs: exact registry names and construction counts.
// Effects: no filesystem, provider or workflow calls; choose before deploying any runtime binding.
func TestPortableTransportConfigurationAndRegistration(t *testing.T) {
	values := map[string]string{}
	get := func(k string) string { return values[k] }
	calls := 0
	stores := func(scheme string) (smsthreads.ObjectStore, error) {
		calls++
		if scheme != "b2" {
			t.Fatal("unexpected scheme")
		}
		return smsthreads.S3Store{}, nil
	}
	if g, e := configurePortableTransport("/shared", get, stores); g != nil || e != nil || calls != 0 {
		t.Fatal("disabled transport constructed")
	}
	for _, settings := range []map[string]string{
		{"PORTABLE_TRANSPORT_ROOT": "/shared/transport"},
		{"PORTABLE_TRANSPORT_ROOT": "relative", "PORTABLE_TRANSPORT_MAX_BYTES": "64", "PORTABLE_TRANSPORT_ATTEMPTS": "3"},
		{"PORTABLE_TRANSPORT_ROOT": "/elsewhere/transport", "PORTABLE_TRANSPORT_MAX_BYTES": "64", "PORTABLE_TRANSPORT_ATTEMPTS": "3"},
		{"PORTABLE_TRANSPORT_ROOT": "/shared", "PORTABLE_TRANSPORT_MAX_BYTES": "64", "PORTABLE_TRANSPORT_ATTEMPTS": "3"},
		{"PORTABLE_TRANSPORT_ROOT": "/shared/transport", "PORTABLE_TRANSPORT_MAX_BYTES": "67108865", "PORTABLE_TRANSPORT_ATTEMPTS": "3"},
		{"PORTABLE_TRANSPORT_ROOT": "/shared/transport", "PORTABLE_TRANSPORT_MAX_BYTES": "64", "PORTABLE_TRANSPORT_ATTEMPTS": "9"},
	} {
		values = settings
		if _, e := configurePortableTransport("/shared", get, stores); e == nil {
			t.Fatal("invalid binding accepted")
		}
	}
	if calls != 0 {
		t.Fatal("invalid config opened native store")
	}
	values = map[string]string{"PORTABLE_TRANSPORT_ROOT": "/shared/transport", "PORTABLE_TRANSPORT_MAX_BYTES": "67108864", "PORTABLE_TRANSPORT_ATTEMPTS": "3"}
	g, e := configurePortableTransport("/shared", get, stores)
	if e != nil || g == nil || calls != 1 || g.Heads != nil || g.Generations != nil {
		t.Fatal("valid explicit config failed")
	}
	base, enabled := &registrationRecorder{}, &registrationRecorder{}
	RegisterAll(base, Registrations{})
	RegisterAll(enabled, Registrations{PortableTransport: g})
	if len(enabled.names) != len(base.names)+2 || len(enabled.workflowNames) != len(base.workflowNames)+1 {
		t.Fatal("wrong registry delta")
	}
	priorNames := append([]string(nil), base.names...)
	restNames := append([]string(nil), enabled.names[2:]...)
	sort.Strings(priorNames)
	sort.Strings(restNames)
	if !reflect.DeepEqual(enabled.names[:2], []string{portabletransport.MaterializeActivity, portabletransport.ReadMembersActivity}) || enabled.workflowNames[0] != portabletransport.WorkflowName || !reflect.DeepEqual(restNames, priorNames) || !reflect.DeepEqual(enabled.workflowNames[1:], base.workflowNames) {
		t.Fatal("existing registry changed or publication registered unbound")
	}
}
