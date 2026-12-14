//go:build !linux

package studioread

import "errors"

func lockSocketDirectory(string) (func(), error) {
	return nil, errors.New("Studio socket listener requires Linux")
}
