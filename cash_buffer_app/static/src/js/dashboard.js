/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, useState, onWillStart, xml } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";

export class PaymentConfirmationDialog extends Component {
    setup() {}
    
    async onConfirm() {
        await this.props.confirm();
        this.props.close();
    }
    
    onCancel() {
        this.props.close();
    }
}
PaymentConfirmationDialog.components = { Dialog };
PaymentConfirmationDialog.template = xml`
    <Dialog title="'Payment Authorization'" size="'md'">
        <div class="d-flex flex-column align-items-center p-4">
            <div class="mb-3">
                <i class="fa fa-shield fa-4x text-primary" style="opacity: 0.8;"></i>
            </div>
            <h3 class="fw-bold text-dark mb-2">Authorize Payments</h3>
            <p class="text-muted text-center fs-5 mb-4">
                You are about to securely validate payments for <strong><t t-esc="props.vendorCount"/></strong> vendor(s).<br/>
                A total amount of <strong class="text-danger fs-3"><t t-esc="props.totalAmount"/></strong> will be deducted from your liquidity.
            </p>
            <div class="alert w-100 mb-0 border-0 text-start shadow-sm" style="background-color: #f8f9fa; border-radius: 12px;">
                <div class="d-flex align-items-center">
                    <div style="min-width: 50px;">
                        <i class="fa fa-envelope-o fa-2x text-info"></i>
                    </div>
                    <div>
                        <strong class="text-dark">Automated Communications</strong><br/>
                        <span class="text-muted" style="font-size: 0.95rem;">Vendors will instantly receive automated "Payment Initiated" and "Payment Confirmed" emails.</span>
                    </div>
                </div>
            </div>
        </div>
        <t t-set-slot="footer">
            <button class="btn btn-primary btn-lg px-4 fw-bold shadow-sm" t-on-click="onConfirm">
                <i class="fa fa-check-circle me-2"></i> Confirm &amp; Pay Now
            </button>
            <button class="btn btn-light btn-lg px-4 text-muted border shadow-sm" t-on-click="onCancel">Cancel</button>
        </t>
    </Dialog>
`;

export class LiquidityDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.action = useService("action");
        this.dialog = useService("dialog");

        // Restore previously selected bank from localStorage
        const savedBankId = parseInt(localStorage.getItem('liquidity_selected_bank_id') || '0');
        const savedBankName = localStorage.getItem('liquidity_selected_bank_name') || 'All Banks (Combined)';

        this.state = useState({
            bufferThreshold: 0.0,
            currentBankBalance: 0.0,
            totalSelectedOut: 0.0,
            projectedBalance: 0.0,
            isSafe: true,
            vendors: [],
            customers: [],
            bankJournals: [],
            selectedBankId: savedBankId,
            selectedBankName: savedBankName,
            showBankDropdown: false,
            showHistoryModal: false,
            activeHistoryTab: 'vendors',
            historyData: null,
        });

        onWillStart(async () => {
            await this.loadData(savedBankId);
        });
    }

    async loadData(selectedBankId = 0) {
        const data = await this.orm.call(
            "cash.buffer.scenario",
            "get_dashboard_data",
            [selectedBankId]
        );
        this.state.bufferThreshold = data.buffer_threshold;
        this.state.currentBankBalance = data.current_bank_balance;
        this.state.bankJournals = data.bank_journals || [];

        this.state.vendors = data.vendors.map(v => ({ ...v, selected: false }));
        this.state.customers = data.customers.map(c => ({ ...c, selected: false }));

        this.computeBalances();
    }

    async onBankChange(ev) {
        const selectedId = parseInt(ev.target.value) || 0;
        this.state.selectedBankId = selectedId;
        await this.loadData(selectedId);
    }

    toggleBankDropdown() {
        this.state.showBankDropdown = !this.state.showBankDropdown;
    }

    async selectBank(id, name) {
        this.state.selectedBankId = id;
        this.state.selectedBankName = name;
        this.state.showBankDropdown = false;
        localStorage.setItem('liquidity_selected_bank_id', id);
        localStorage.setItem('liquidity_selected_bank_name', name);
        await this.loadData(id);
    }

    async showHistory() {
        const data = await this.orm.call('cash.buffer.scenario', 'get_payment_history', [this.state.selectedBankId]);
        this.state.historyData = data;
        this.state.showHistoryModal = true;
    }

    closeHistory() {
        this.state.showHistoryModal = false;
    }

    getStatusBadge(status) {
        const map = {
            'paid':       { label: 'Paid',       color: '#16a34a', bg: '#f0fdf4' },
            'in_payment': { label: 'In Payment',  color: '#1e40af', bg: '#eff6ff' },
            'partial':    { label: 'Partial',     color: '#b45309', bg: '#fffbeb' },
        };
        return map[status] || { label: status, color: '#64748b', bg: '#f8fafc' };
    }

    computeBalances() {
        let totalOut = 0;
        for (const v of this.state.vendors) {
            if (v.selected) {
                totalOut += v.amount;
            }
        }
        this.state.totalSelectedOut = totalOut;
        this.state.projectedBalance = this.state.currentBankBalance - totalOut;
        this.state.isSafe = this.state.projectedBalance >= this.state.bufferThreshold;
    }

    formatCurrency(amount) {
        return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(amount);
    }

    getBufferPercentage() {
        if (this.state.currentBankBalance === 0) return 0;
        let percentage = (this.state.projectedBalance / this.state.currentBankBalance) * 100;
        if (percentage < 0) return 0;
        if (percentage > 100) return 100;
        return percentage;
    }

    totalVendorsAmount() {
        return this.state.vendors.reduce((sum, v) => sum + v.amount, 0);
    }

    totalCustomersAmount() {
        return this.state.customers.reduce((sum, c) => sum + c.amount, 0);
    }

    allVendorsSelected() {
        return this.state.vendors.length > 0 && this.state.vendors.every(v => v.selected);
    }

    toggleAllVendors(ev) {
        const checked = ev.target.checked;
        for (const v of this.state.vendors) {
            v.selected = checked;
        }
        this.computeBalances();
    }

    allCustomersSelected() {
        return this.state.customers.length > 0 && this.state.customers.every(c => c.selected);
    }

    toggleAllCustomers(ev) {
        const checked = ev.target.checked;
        for (const c of this.state.customers) {
            c.selected = checked;
        }
    }

    async payVendors() {
        if (!this.state.selectedBankId || this.state.selectedBankId === 0) {
            this.notification.add("You must select a specific Bank from the top dropdown (e.g., HDFC Bank) before processing payments. You cannot pay using 'All Banks (Combined)'.", {
                type: "danger",
                title: "Bank Selection Required"
            });
            return;
        }

        if (this.state.vendors.length === 0) {
            this.notification.add("No pending bills available or left to pay.", {
                type: "warning",
                title: "No Bills"
            });
            return;
        }

        const selectedIds = this.state.vendors.filter(v => v.selected).map(v => v.id);

        if (selectedIds.length === 0) {
            this.notification.add("Please select at least one vendor bill to pay.", {
                type: "warning",
                title: "Selection Required"
            });
            return;
        }

        if (!this.state.isSafe) {
            this.notification.add("Payment Blocked! Processing these payments will drop your bank balance below your Minimum Buffer threshold.", {
                type: "danger",
                title: "Invalid Operation",
                sticky: false,
            });
            return;
        }

        this.dialog.add(PaymentConfirmationDialog, {
            vendorCount: selectedIds.length,
            totalAmount: this.formatCurrency(this.state.totalSelectedOut),
            confirm: async () => {
                try {
                    const result = await this.orm.call("cash.buffer.scenario", "api_pay_bills", [selectedIds, this.state.selectedBankId]);
                    if (result.success) {
                        const bankLabel = result.journal_name ? ` via ${result.journal_name}` : '';
                        this.notification.add(`Selected bills have been paid${bankLabel}.`, {
                            type: "success",
                            title: "Success"
                        });
                        await this.loadData(this.state.selectedBankId);
                    } else {
                        this.notification.add(result.error || "An unknown error occurred during payment.", {
                            type: "danger",
                            title: "Payment Failed"
                        });
                    }
                } catch (e) {
                    this.notification.add("Payment failed: " + e.message, { type: 'danger' });
                }
            }
        });
    }

    async sendReminders() {
        const selectedIds = this.state.customers.filter(c => c.selected).map(c => c.id);

        if (this.state.customers.length === 0) {
            this.notification.add("No pending customer invoices available.", {
                type: "warning",
                title: "No Invoices"
            });
            return;
        }

        if (selectedIds.length === 0) {
            this.notification.add("Please select at least one customer to send a reminder.", {
                type: "warning",
                title: "Selection Required"
            });
            return;
        }

        try {
            await this.orm.call("cash.buffer.scenario", "api_send_reminders", [selectedIds]);
            this.notification.add("Reminders sent successfully.", {
                type: "success",
                title: "Sent"
            });
            // Deselect customers after sending
            for (const c of this.state.customers) {
                c.selected = false;
            }
        } catch (error) {
            console.error(error);
        }
    }

    async sendSingleReminder(moveId) {
        try {
            const result = await this.orm.call("cash.buffer.scenario", "api_send_single_customer_reminder", [moveId]);
            if (result.success) {
                this.notification.add(`Reminder & Invoice sent to ${result.partner_name}.`, {
                    type: "success",
                    title: "Sent"
                });
            } else {
                this.notification.add(result.error || "Failed to send reminder", {
                    type: "danger",
                    title: "Error"
                });
            }
        } catch (error) {
            console.error(error);
        }
    }

    async sendVendorEmail(moveId, type) {
        try {
            const result = await this.orm.call("cash.buffer.scenario", "api_send_single_vendor_email", [moveId, type]);
            if (result.success) {
                const msg = type === 'sent' 
                    ? `Payment confirmation sent to ${result.partner_name}.` 
                    : `Strategic delay notice sent to ${result.partner_name}.`;
                this.notification.add(msg, {
                    type: type === 'sent' ? "success" : "warning",
                    title: "Notice Sent"
                });
            } else {
                this.notification.add(result.error || "Failed to send email", {
                    type: "danger",
                    title: "Error"
                });
            }
        } catch (error) {
            console.error(error);
        }
    }
}

LiquidityDashboard.template = "cash_buffer_app.LiquidityDashboard";

registry.category("actions").add("cash_buffer_app.dashboard", LiquidityDashboard);
