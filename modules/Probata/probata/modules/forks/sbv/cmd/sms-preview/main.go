// sms-preview reads a completed SBV cache without opening the backup or writing RAW.
package main

import (
	"encoding/json"
	"log"
	"os"

	"github.com/lowcarbdev/sbv/internal"
)

func main() {
	if len(os.Args) != 2 {
		log.Fatal("expected an SBV cache path")
	}
	threads := map[string][]string{}
	seen := map[string]bool{}
	err := internal.WalkSMSIdentities(os.Args[1], func(key, id, _, _, _ string) {
		if !seen[id] {
			threads[key] = append(threads[key], id)
			seen[id] = true
		}
	})
	if err != nil {
		log.Fatal(err)
	}
	if err := json.NewEncoder(os.Stdout).Encode(threads); err != nil {
		log.Fatal(err)
	}
}
