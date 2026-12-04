import { test, expect } from '@playwright/test'

test('client-side validation blocks bad input', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Request refund' }).click()
  await expect(page.getByRole('alert')).toHaveText('Order id is required')
  await page.getByLabel('order id').fill('A1'); await page.getByLabel('amount').fill('abc')
  await page.getByRole('button', { name: 'Request refund' }).click()
  await expect(page.getByRole('alert')).toContainText('positive dollar amount')
})

test('a refund goes REQUESTED -> SETTLED, a 13-cent amount is DECLINED, and over-limit is REJECTED', async ({ page }) => {
  await page.goto('/')
  for (const [order, amt] of [['ord-ok', '25.00'], ['ord-declined', '20.13'], ['ord-big', '5000.00']]) {
    await page.getByLabel('order id').fill(order); await page.getByLabel('amount').fill(amt)
    await page.getByRole('button', { name: 'Request refund' }).click()
  }
  await expect(page.getByTestId('status-ord-ok')).toHaveText('SETTLED', { timeout: 30000 })
  await expect(page.getByTestId('status-ord-declined')).toHaveText('DECLINED', { timeout: 30000 })
  await expect(page.getByTestId('status-ord-big')).toHaveText('REJECTED', { timeout: 30000 })
})
