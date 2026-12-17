package profferworker

import (
	"reflect"
	"sort"
	"testing"

	"github.com/Cursedpotential/probata/engine/acquisition"
	"github.com/Cursedpotential/probata/engine/extraction/portabletransport"
)

// TestPortableTransportConfigurationAndRegistration verifies explicit opt-in and native client reuse.
// Inputs: absent/partial/invalid/valid config; outputs: exact registry names and construction counts.
// Effects: no filesystem, provider or workflow calls; choose before deploying any runtime binding.
func TestPortableTransportConfigurationAndRegistration(t *testing.T) {
	values := map[string]string{}
	get := func(k string) string { return values[k] }
	clients, err := humanObjectClients(map[string]string{"linode": "/run/secrets/linode"})
	if err != nil {
		t.Fatal(err)
	}
	source := &acquisition.HumanObjectSource{Clients: clients}
	if g, e := configurePortableTransport("/shared", get, nil); g != nil || e != nil {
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
		if _, e := configurePortableTransport("/shared", get, source); e == nil {
			t.Fatal("invalid binding accepted")
		}
	}
	values = map[string]string{"PORTABLE_TRANSPORT_ROOT": "/shared/transport", "PORTABLE_TRANSPORT_MAX_BYTES": "67108864", "PORTABLE_TRANSPORT_ATTEMPTS": "3"}
	g, e := configurePortableTransport("/shared", get, source)
	if e != nil || g == nil || g.Spool.Source != source || g.Heads != nil || g.Generations != nil {
		t.Fatal("valid explicit config failed")
	}
	if _, err := configurePortableTransport("/shared", get, &acquisition.HumanObjectSource{}); err == nil {
		t.Fatal("transport accepted no configured native source")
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
