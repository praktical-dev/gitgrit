package cmd

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"reflect"
	"strings"
	"sync/atomic"
	"testing"

	"github.com/google/uuid"

	"github.com/kfirzvi-com/gitgrit/cli/internal/api"
)

func TestProviderOfModel(t *testing.T) {
	anthropic := api.LLMProvider{Id: uuid.New(), DisplayName: "Anthropic", Models: []string{"haiku", "sonnet"}}
	proxy := api.LLMProvider{Id: uuid.New(), DisplayName: "Proxy", Models: []string{"haiku", "qwen"}}
	all := []api.LLMProvider{anthropic, proxy}

	if p, err := providerOfModel(all, "sonnet", ""); err != nil || p.Id != anthropic.Id {
		t.Errorf("only Anthropic offers sonnet: got %v, %v", p.DisplayName, err)
	}
	if _, err := providerOfModel(all, "haiku", ""); err == nil || !strings.Contains(err.Error(), "--provider") {
		t.Errorf("two offer haiku: want a --provider hint, got %v", err)
	}
	if p, err := providerOfModel(all, "haiku", "proxy"); err != nil || p.Id != proxy.Id {
		t.Errorf("--provider by name: got %v, %v", p.DisplayName, err)
	}
	if p, err := providerOfModel(all, "custom-model", anthropic.Id.String()); err != nil || p.Id != anthropic.Id {
		t.Errorf("--provider by id, a model not in its list: got %v, %v", p.DisplayName, err)
	}
	if _, err := providerOfModel(all, "opus", ""); err == nil {
		t.Error("nobody offers opus: want an error")
	}
}

func TestSplitList(t *testing.T) {
	if got := splitList(" a, b,,c "); !reflect.DeepEqual(got, []string{"a", "b", "c"}) {
		t.Errorf("got %v", got)
	}
}

// fakeLLMAPI serves adding a provider and its GET: the models are being
// found for the first polls, then found.
func fakeLLMAPI(t *testing.T, models []string, note string) *httptest.Server {
	var polls atomic.Int32
	id := "22222222-3333-4444-5555-666666666666"
	provider := func(status string, models []string, note string) map[string]any {
		return map[string]any{
			"id": id, "provider_type": "anthropic", "display_name": "Anthropic", "base_url": "",
			"models": models, "roles": []string{}, "created_at": "2026-12-19T10:00:00Z",
			"models_status": status, "models_note": note, "models_checked_at": nil,
		}
	}
	prefix := "/api/v1/workspaces/" + wsID + "/llm/providers/"
	mux := http.NewServeMux()
	mux.HandleFunc(prefix, func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusCreated)
		json.NewEncoder(w).Encode(provider("finding", []string{}, ""))
	})
	mux.HandleFunc(prefix+id+"/", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		if polls.Add(1) < 3 {
			json.NewEncoder(w).Encode(provider("finding", []string{}, ""))
			return
		}
		json.NewEncoder(w).Encode(provider("ready", models, note))
	})
	return httptest.NewServer(mux)
}

func TestProviderAddWaitsForTheModels(t *testing.T) {
	srv := fakeLLMAPI(t, []string{"haiku", "sonnet"}, "")
	defer srv.Close()
	t.Setenv("GITGRIT_LLM_API_KEY", "sk-test")
	out, err := runCLI(t, srv, "llm", "provider", "add", "--type", "anthropic")
	if err != nil || !strings.Contains(out, "Added Anthropic: 2 models this key can use.") {
		t.Fatalf("err %v; output:\n%s", err, out)
	}
}

func TestProviderAddSaysWhyNoModelWasFound(t *testing.T) {
	srv := fakeLLMAPI(t, []string{}, "Your credits are depleted")
	defer srv.Close()
	t.Setenv("GITGRIT_LLM_API_KEY", "sk-test")
	out, err := runCLI(t, srv, "llm", "provider", "add", "--type", "anthropic")
	if err != nil || !strings.Contains(out, "The provider said: Your credits are depleted.") {
		t.Fatalf("err %v; output:\n%s", err, out)
	}
}
