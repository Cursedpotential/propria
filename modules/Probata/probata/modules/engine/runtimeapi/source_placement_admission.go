package runtimeapi

import (
	"context"
	"github.com/Cursedpotential/probata/engine/placement"
)

// UseSourcePlacement configures independent proof readback for explicit processing requests.
// Inputs: shared catalog/provider admission service, optionally nil when unconfigured; outputs: none.
// Effects: handler dependency assignment only; nil denies new starts while discovery and review reads remain available.
func (h *PreviewHTTPHandler) UseSourcePlacement(s interface {
	Admit(context.Context, placement.AdmissionRequest) (placement.Admission, error)
}) { h.placementAdmission = s }
