import { Head, Chip } from './parts';
import { ItemPicker } from './ItemPicker';
import { useWords } from './words';

const TONE = { IN: 'green', LOW: 'gold', OUT: 'red' } as const;

/** "See stock": in stock, low or out in the person's own store. */
export default function StockPage() {
  const { t } = useWords();
  return (
    <>
      <Head title={t('tile.stock')} sub={t('tile.stockSub')} back="/m" />
      <div className="br-m-body">
        <ItemPicker
          action={(i) => <Chip tone={TONE[i.level]}>{t(`levelShort.${i.level}`)}</Chip>}
        />
      </div>
    </>
  );
}
