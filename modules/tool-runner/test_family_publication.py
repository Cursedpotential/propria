"""Verify private Family assets cannot be copied into a Git source bundle.

Inputs: synthetic plugin trees. Outputs: storage/hash assertions and refusal checks.
Effects: isolated test files only; no original assets, network or case operations.
"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from generate_family_library import generate


class PublicationTests(unittest.TestCase):
    """Exercise publication boundaries with synthetic nonprivate content."""

    def setUp(self):
        self.root=Path(tempfile.mkdtemp(prefix='family-boundary-'))
        self.source=self.root/'source';self.public=self.root/'public';self.private=self.root/'private'
        for path,data in {'.claude-plugin/plugin.json':'{"version":"test"}',
                          'skills/example/SKILL.md':'---\nname: example\ndescription: Test.\n---\n',
                          'content/tools/test.json':'{"example":true}'}.items():
            destination=self.source/path;destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_text(data,encoding='utf-8')

    def test_missing_or_git_private_root_fails_before_public_writes(self):
        with self.assertRaises(ValueError):generate(self.source,self.public)
        self.assertFalse(self.public.exists())
        checkout=self.root/'checkout';(checkout/'.git').mkdir(parents=True)
        with self.assertRaises(ValueError):generate(self.source,self.public,checkout/'assets')
        self.assertFalse(self.public.exists())

    def test_split_storage_preserves_original_hashes(self):
        manifest=generate(self.source,self.public,self.private)
        self.assertEqual(manifest['storage_counts'],{'public':1,'private':1})
        self.assertFalse((self.public/'content').exists())
        for entry in manifest['files']:
            root=self.private if entry['storage']=='private' else self.public
            self.assertEqual(hashlib.sha256((root/entry['path']).read_bytes()).hexdigest(),entry['sha256'])
            self.assertEqual((root/entry['path']).read_bytes(),(self.source/entry['path']).read_bytes())


if __name__=='__main__':unittest.main()
