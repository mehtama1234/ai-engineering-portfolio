import type { CSSProperties, ReactNode } from 'react';
import { EaxCard as BaseEaxCard } from '@mehtama1234/signal-desk-ui/boards/reexports/AtBrief';

type BaseProps = Parameters<typeof BaseEaxCard>[0];

export interface StyledEaxCardProps extends BaseProps {
  style?: CSSProperties;
  children: ReactNode;
}

export function EaxCard({ style, children, ...rest }: StyledEaxCardProps) {
  return (
    <BaseEaxCard {...rest}>
      {style ? <div style={style}>{children}</div> : children}
    </BaseEaxCard>
  );
}
