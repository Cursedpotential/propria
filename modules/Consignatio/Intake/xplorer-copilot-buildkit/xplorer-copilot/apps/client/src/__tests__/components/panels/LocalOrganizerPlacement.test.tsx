import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import OrganizerTabContent from '@/components/panels/performance/PerformanceCharts';
import { TauriAPI, type OrganizationAnalysis, type OrganizationPlan } from '@/lib/tauri-api';
import en from '@/locales/en.json';

// Use concrete icon exports: the shared Proxy fixture supplies a callable then property.
vi.mock('lucide-react', () =>
  Object.fromEntries(
    [
      'Image',
      'Film',
      'Music',
      'FileText',
      'Laptop',
      'ArchiveX',
      'BarChart3',
      'FolderClosed',
      'FolderOpen',
      'CalendarDays',
      'Tag',
    ].map((name) => [name, () => null]),
  ),
);

vi.mock('@/lib/tauri-api', () => ({
  TauriAPI: {
    analyzeDirectory: vi.fn(),
    previewOrganization: vi.fn(),
    executeOrganization: vi.fn(),
  },
}));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, values: Record<string, number> = {}) => {
      const label =
        en.intakePlacement[key.replace('intakePlacement.', '') as keyof typeof en.intakePlacement];
      if (typeof label !== 'string') return key;
      return label.replace(/{{(\w+)}}/g, (_, name: string) => String(values[name] ?? ''));
    },
  }),
}));

describe('local organizer placement boundary', () => {
  it('reports actual moved and skipped counts without claiming permanent placement', async () => {
    const analysis: OrganizationAnalysis = {
      categories: [],
      suggestions: [
        {
          suggested_name: 'Documents',
          target_path: 'E:/synthetic/Documents',
          files_to_move: ['one.txt', 'two.txt'],
          reason: 'Synthetic grouping',
          category: 'type',
        },
      ],
      duplicate_summary: null,
      insights: {
        total_files: 2,
        total_size: 2,
        avg_file_size: 1,
        largest_files: [],
        oldest_files: [],
        newest_files: [],
        type_distribution: [],
        files_by_month: [],
      },
      is_project: false,
      project_type: null,
    };
    const plan: OrganizationPlan = {
      creates: [],
      moves: ['one', 'two'].map((name) => ({
        from: `E:/synthetic/${name}.txt`,
        to: `E:/synthetic/Documents/${name}.txt`,
        reason: 'Synthetic grouping',
      })),
    };
    vi.mocked(TauriAPI.analyzeDirectory).mockResolvedValue(analysis);
    vi.mocked(TauriAPI.previewOrganization).mockResolvedValue(plan);
    vi.mocked(TauriAPI.executeOrganization).mockResolvedValue(1);
    const alert = vi.spyOn(window, 'alert').mockImplementation(() => {});
    render(<OrganizerTabContent currentPath="E:/synthetic" />);
    expect(screen.getByText(en.intakePlacement.localOnly)).toBeInTheDocument();
    expect(screen.getByText(en.intakePlacement.localDescription)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole('checkbox'));
    fireEvent.click(screen.getByRole('button', { name: 'Preview' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Confirm' }));
    await waitFor(() =>
      expect(alert).toHaveBeenCalledWith(
        'Moved 1 of 2 local files. 1 moves were skipped. Permanent B2 placement was not checked.',
      ),
    );
    expect(TauriAPI.executeOrganization).toHaveBeenCalledWith(plan);
    alert.mockRestore();
  });
});
