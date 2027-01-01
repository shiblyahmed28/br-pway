import { Alert, Button, Segmented } from 'antd';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { OfficeDetail, OfficeNode } from '@/api/brOrg';
import { fetchOffice, useOfficeTree } from '@/api/brOrg';
import { useCan } from '@/auth/useCan';
import { LoadingState } from '@/components/states';
import { formatNumber } from '@/features/br-common/format';
import { BR_ORG_COLORS, BR_OFFICE_STATUS_COLORS } from '@/theme/br/tokens';
import { BR_ORG_NS, registerBrOrgStrings } from './i18n';
import { allowedActions, OfficeDrawer } from './OfficeDrawer';
import { OfficeForm } from './OfficeForm';
import { filterZone, layoutOrganogram, levelColor, readableOn, topNode } from './orgLayout';
import { flattenOffices, storeCounts } from './officeTree';
import { printScale, useViewport } from './useViewport';
import './br-org.css';

registerBrOrgStrings();

/** Only while this page is open: the dashboard and other pages print on their own paper. */
const PAPER = '@page { size: A3 landscape; margin: 10mm; }';

const SYMBOL = { in: '+', out: '−', fit: '⤢' } as const;

/** The office hierarchy as a zoomable chart (docs/mockup/theme.html#org) with an office drawer. */
export function OrganogramPage() {
  const { t, i18n } = useTranslation(BR_ORG_NS);
  const can = useCan();
  const tree = useOfficeTree();
  const [zone, setZone] = useState('all');
  const [selected, setSelected] = useState<string | null>(null);
  const [form, setForm] = useState<{ office: OfficeDetail | null; parent: string | null } | null>(
    null,
  );
  const lang = i18n.language;
  const bn = lang === 'bn';
  const actions = allowedActions(can);

  const roots = useMemo(() => tree.data ?? [], [tree.data]);
  const zones = roots[0]?.children ?? [];
  const layout = useMemo(() => layoutOrganogram(filterZone(roots, zone)), [roots, zone]);
  const top = topNode(layout.nodes);
  const content = useMemo(() => ({ w: layout.width, h: layout.height }), [layout]);
  const centreX = top ? top.x + top.w / 2 : 0;
  const { setWrap, view, fit, zoomBy, handlers } = useViewport(content, centreX);
  const counts = useMemo(() => storeCounts(roots), [roots]);
  const nodeByKey = useMemo(() => new Map(flattenOffices(roots).map((o) => [o.key, o])), [roots]);
  const byKey = useMemo(() => new Map(layout.nodes.map((n) => [n.key, n])), [layout]);
  const nodeName = (o: OfficeNode) => (bn ? o.name_bn : o.name_en);
  const n = (value: number) => formatNumber(value, lang);

  const openEdit = async () => {
    if (!selected) return;
    setForm({ office: await fetchOffice(selected), parent: null });
  };

  if (tree.isLoading) return <LoadingState />;
  if (tree.isError) return <Alert type="error" message={t('loadFailed')} showIcon />;

  const paths: string[] = [];
  for (const link of layout.links) {
    const p = byKey.get(link.parent);
    if (!p) continue;
    const kids = link.children.flatMap((k) => byKey.get(k) ?? []);
    const first = kids[0];
    const last = kids[kids.length - 1];
    if (!first || !last) continue;
    const cx = (a: { x: number; w: number }) => a.x + a.w / 2;
    if (link.kind === 'bus') {
      const by = first.y - 14;
      paths.push(`M${cx(p)},${p.y + p.h}V${by}`);
      if (kids.length > 1) paths.push(`M${cx(first)},${by}H${cx(last)}`);
      kids.forEach((c) => paths.push(`M${cx(c)},${by}V${c.y}`));
    } else {
      const x = p.x + 6;
      paths.push(`M${x},${p.y + p.h}V${last.y + last.h / 2}`);
      kids.forEach((c) =>
        paths.push(`M${x},${c.y + c.h / 2}H${c.x}`, `M${c.x - 5},${c.y + c.h / 2 - 4}l5,4l-5,4`),
      );
    }
  }

  return (
    <div className="br-org">
      <div className="br-org-crumb">{t('breadcrumb')}</div>
      <div className="br-org-top">
        <div>
          <h1>{t('title')}</h1>
          <p className="br-org-sub">{actions.manageOffice ? t('subtitle') : t('subtitleRead')}</p>
        </div>
        <div className="br-org-actions">
          <Segmented
            value={zone}
            onChange={(v) => setZone(String(v))}
            options={[
              { value: 'all', label: t('zone.all') },
              ...zones.map((z) => ({ value: z.key, label: nodeName(z) })),
            ]}
          />
          <style>{PAPER}</style>
          <Button onClick={() => window.print()}>{t('export')}</Button>
          {actions.manageOffice && (
            <Button type="primary" onClick={() => setForm({ office: null, parent: null })}>
              + {t('newOffice')}
            </Button>
          )}
        </div>
      </div>

      {layout.nodes.length === 0 ? (
        <Alert type="info" message={t('empty')} showIcon />
      ) : (
        <div className="br-org-wrap br-org-print" ref={setWrap} {...handlers}>
          <div
            className="br-org-canvas"
            style={{
              width: layout.width,
              height: layout.height,
              transform: `translate(${view.x}px, ${view.y}px) scale(${view.scale})`,
              ['--print-scale' as string]: printScale(content),
            }}
          >
            {layout.bands.map((b) => (
              <div key={b.rank}>
                <div
                  className="br-org-band"
                  style={{ top: b.y, height: b.h, width: layout.width, background: b.color }}
                />
                <div
                  className="br-org-bandlbl"
                  style={{
                    top: b.y + 4,
                    height: b.h - 8,
                    background: b.labelColor,
                    color: readableOn(b.labelColor),
                  }}
                >
                  {bn ? b.levelName.bn : b.levelName.en}
                </div>
              </div>
            ))}
            <svg
              className="br-org-links"
              width={layout.width}
              height={layout.height}
              fill="none"
              stroke={BR_ORG_COLORS.link}
              strokeWidth="1.3"
              aria-hidden="true"
            >
              {paths.map((d, i) => (
                <path key={i} d={d} />
              ))}
            </svg>
            {layout.nodes.map((ln) => {
              const o = ln.office;
              const status =
                o.status === 'PROPOSED'
                  ? BR_OFFICE_STATUS_COLORS.proposed
                  : o.status === 'PREPARING'
                    ? BR_OFFICE_STATUS_COLORS.preparing
                    : null;
              const bg =
                o.status === 'CLOSED'
                  ? BR_ORG_COLORS.inactive
                  : (status ?? levelColor(o.level_rank));
              return (
                <button
                  type="button"
                  key={ln.key}
                  data-no-pan
                  data-testid={`org-node-${o.key}`}
                  className={`br-org-node${selected === o.key ? ' sel' : ''}`}
                  style={{
                    left: ln.x,
                    top: ln.y,
                    width: ln.w,
                    minHeight: ln.h,
                    background: bg,
                    color: readableOn(bg),
                  }}
                  onClick={() => setSelected(o.key)}
                >
                  <b>{nodeName(o)}</b>
                  <span className="br-org-code">
                    ({o.display_code}){o.status === 'PROPOSED' ? ` ${t('proposedTag')}` : ''}
                  </span>
                  {o.has_store && o.holders_count > 0 && (
                    <span className="br-org-users">
                      {t('nodeUsers', { n: n(o.holders_count) })}
                    </span>
                  )}
                </button>
              );
            })}
          </div>
          <div className="br-org-tools" data-no-pan>
            <Button aria-label={t('zoomIn')} onClick={() => zoomBy(1.2)}>
              {SYMBOL.in}
            </Button>
            <Button aria-label={t('zoomOut')} onClick={() => zoomBy(1 / 1.2)}>
              {SYMBOL.out}
            </Button>
            <Button aria-label={t('fit')} onClick={fit}>
              {SYMBOL.fit}
            </Button>
          </div>
          <div className="br-org-legend" data-no-pan>
            <span>
              <i style={{ background: BR_OFFICE_STATUS_COLORS.live }} />
              {t('legend.live')}: {n(counts.LIVE)}
            </span>
            <span>
              <i style={{ background: BR_OFFICE_STATUS_COLORS.proposed }} />
              {t('legend.proposed')}: {n(counts.PROPOSED)}
            </span>
            <span>
              <i style={{ background: BR_OFFICE_STATUS_COLORS.preparing }} />
              {t('legend.preparing')}: {n(counts.PREPARING)}
            </span>
            <span className="br-org-sub">{t('hint')}</span>
          </div>
        </div>
      )}

      <OfficeDrawer
        officeKey={selected}
        node={selected ? (nodeByKey.get(selected) ?? null) : null}
        actions={actions}
        onClose={() => setSelected(null)}
        onEdit={() => void openEdit()}
        onChild={() => setForm({ office: null, parent: selected })}
      />
      <OfficeForm
        open={form !== null}
        tree={roots}
        office={form?.office}
        parentKey={form?.parent}
        onClose={() => setForm(null)}
        onSaved={(key) => setSelected(key)}
      />
    </div>
  );
}

export default OrganogramPage;
