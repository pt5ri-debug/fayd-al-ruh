import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { backendStatus } from '@/lib/backend/status'
import { useI18n } from '@/lib/i18n/i18n-provider'

export interface IntegrationDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
}

export function IntegrationDialog({ open, onOpenChange }: IntegrationDialogProps) {
  const { t } = useI18n()
  const status = backendStatus()

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl" closeLabel={t('common.close')}>
        <DialogHeader>
          <DialogTitle>{t('backend.dialog.title')}</DialogTitle>
          <DialogDescription>{t('backend.dialog.description')}</DialogDescription>
        </DialogHeader>

        <section className="space-y-2" aria-labelledby="backend-blockers">
          <h3 id="backend-blockers" className="text-sm font-semibold">
            {t('backend.dialog.blockerTitle')}
          </h3>
          <ul className="list-disc space-y-1.5 ps-5 text-sm leading-6 text-muted-foreground">
            {status.blockerKeys.map((key) => (
              <li key={key}>{t(key)}</li>
            ))}
          </ul>
        </section>

        <section className="space-y-2 rounded-lg border bg-muted/30 p-4" aria-labelledby="backend-next-step">
          <h3 id="backend-next-step" className="text-sm font-semibold">
            {t('backend.dialog.nextStepTitle')}
          </h3>
          <p className="text-sm leading-6 text-muted-foreground">{t(status.nextStepKey)}</p>
        </section>

        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            {t('backend.dialog.close')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
