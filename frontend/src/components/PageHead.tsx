import type { ReactNode } from 'react';

interface Props {
  title: string;
  note?: string;
  actions?: ReactNode;
}

/** Title, one line of context and the actions on the right (docs/mockup/README.md layout rules). */
export function PageHead({ title, note, actions }: Props) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {note && <div className="muted">{note}</div>}
      </div>
      {actions && <div className="actions">{actions}</div>}
    </div>
  );
}
