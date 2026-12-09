// Command proffer-worker runs the sole production worker for
// engine/proffer.ProfferWorkflow and all 23 of its atomic Activities.
//
// It also serves the engine agent's endpoint (engine/agent) when PROFFER_AGENT_LISTEN is set; unset, there is no
// listener and the worker behaves exactly as before. Byline: Claude Code · Opus 5.5 · 2026-11-20 (task goagent).
package main

import (
	"context"
	"errors"
	"log/slog"
	"os"
	"os/signal"
	"syscall"

	"github.com/Cursedpotential/probata/engine/agent"
	"github.com/Cursedpotential/probata/engine/extraction/model"
	"github.com/Cursedpotential/probata/engine/historyagent"
	"github.com/Cursedpotential/probata/engine/profferworker"
	"go.temporal.io/sdk/client"
)

func main() {
	cfg, err := profferworker.LoadConfig()
	if err != nil {
		slog.Error("universal import worker configuration invalid", "error", err)
		os.Exit(1)
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	startAgent(ctx, cfg)
	if err := profferworker.Run(ctx, cfg); err != nil {
		slog.Error("universal import worker stopped", "error", err)
		os.Exit(1)
	}
}

// startAgent starts the agent endpoint in the background when PROFFER_AGENT_LISTEN is set.
// Inputs: the worker config (Temporal address, namespace, task queue) and the environment (PROFFER_AGENT_*,
// ENTITY_MODEL_* through extraction/model, BRAIN_* unused here). Outputs: none. Effects: one Temporal client and one
// TCP listener. A misconfigured agent is logged loudly and left off; it never stops the worker.
func startAgent(ctx context.Context, cfg profferworker.Config) {
	address, err := agent.ListenAddress(os.Getenv)
	if err != nil {
		slog.Error("agent endpoint not started", "error", err)
		return
	}
	if address == "" {
		return
	}
	if err := runAgent(ctx, cfg, address); err != nil {
		slog.Error("agent endpoint not started", "error", err)
	}
}

// runAgent builds the agent and serves it in a goroutine.
// Inputs: the worker config and the bind address. Outputs: an error when the agent cannot be built. Effects: one
// Temporal client dial and the listener goroutine; the client closes when ctx ends.
func runAgent(ctx context.Context, cfg profferworker.Config, address string) error {
	settings, err := agent.SettingsFromEnv(cfg.TemporalTaskQueue, os.Getenv)
	if err != nil {
		return err
	}
	modelConfig, err := model.ConfigFromEnv()
	if err != nil {
		if errors.Is(err, model.ErrDisabled) {
			return errors.New("agent needs the LiteLLM model: set " + model.EnvAPIKeyFile)
		}
		return err
	}
	temporalClient, err := client.Dial(client.Options{HostPort: cfg.TemporalHostPort, Namespace: cfg.TemporalNamespace})
	if err != nil {
		return err
	}
	set := &agent.Tools{Temporal: temporalClient, Settings: settings, Schedule: agent.NewQueueSchedule(temporalClient)}
	toolList := set.All()
	executor, err := agent.NewExecutor(modelConfig, toolList, settings.MaxIterations)
	if err != nil {
		temporalClient.Close()
		return err
	}
	handler, err := agent.NewHandler(executor, toolList, os.Getenv(agent.TokenFileEnv))
	if err != nil {
		temporalClient.Close()
		return err
	}
	handler.History = func(ctx context.Context, request historyagent.Request) (historyagent.Answer, error) {
		return historyagent.Run(ctx, request, modelConfig, os.Getenv("PLATFORM_API_URL"))
	}
	go func() {
		defer temporalClient.Close()
		if err := agent.Serve(ctx, address, handler); err != nil {
			slog.Error("agent endpoint stopped", "error", err)
		}
	}()
	return nil
}
