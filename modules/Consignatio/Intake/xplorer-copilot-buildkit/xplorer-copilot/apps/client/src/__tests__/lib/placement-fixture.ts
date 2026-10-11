import type { PlacementOperation, PlacementReceipt, PlacementUnit } from '@/lib/intake-placement';

export const unit: PlacementUnit = {
  unit_id: 'unit-one',
  unit_slug: 'native-export',
  identity_ref: 'acquisition:one',
  identity_verified: true,
  content_version: 'content-one',
  member_revision: 2,
  revision: 3,
  boundary: 'atomic-package',
  category: 'exports',
  package_format: 'native-zip-set',
  members: [1, 2].map((index) => ({
    member_id: `part-${index}`,
    native_path: `native/part00${index}.zip`,
    required: true,
    sha256: String(index).repeat(64),
    bytes: 10,
    source: {
      provider: 'upload',
      bucket: '',
      key: String(index).repeat(64),
      version_id: String(index).repeat(64),
    },
  })),
};

export const operation: PlacementOperation = {
  revision: 1,
  state: 'planned',
  attempts: 0,
  members: [],
  plan: {
    operation_id: 'intake-operation-one',
    fingerprint: 'plan-fingerprint',
    unit,
    home: {
      provider: 'b2',
      bucket: 'synthetic',
      key: 'SourceCorpus/exports/native-export',
      version_id: '',
    },
    members: unit.members.map((member) => ({
      member,
      retain: false,
      destination: {
        provider: 'b2',
        bucket: 'synthetic',
        key: `SourceCorpus/exports/native-export/${member.native_path}`,
        version_id: '',
      },
    })),
  },
};

export const receipt: PlacementReceipt = {
  receipt_id: 'receipt-one',
  operation_id: operation.plan.operation_id,
  fingerprint: operation.plan.fingerprint,
  unit_id: unit.unit_id,
  content_version: unit.content_version,
  member_revision: unit.member_revision,
  home: operation.plan.home,
  members: operation.plan.members.map(({ member, destination }) => ({
    member_id: member.member_id,
    location: { ...destination, version_id: `version-${member.member_id}` },
    sha256: member.sha256,
    bytes: member.bytes,
    verified: true,
  })),
};
export const completed: PlacementOperation = {
  ...operation,
  state: 'completed',
  receipt_id: receipt.receipt_id,
  members: receipt.members,
};
