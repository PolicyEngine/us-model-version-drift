def fetch(where, sha):
    subprocess.run(["git", "init", "-q", where], check=True)
    versions.fetch(where, [sha])
    subprocess.run(["git", "-C", where, "checkout", "-q", "--detach", versions.commit(where, sha)], check=True)


class Child:
    def __init__(self, repo):
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{repo!r}]; sys.argv=['child',{repo!r}]; runpy.run_path({str(HERE / 'child.py')!r}, run_name='__main__')"
        self.p = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ))

    def ask(self, **what):
        self.p.stdin.write(json.dumps(what) + "\n"); self.p.stdin.flush()

    def get(self):
        line = self.p.stdout.readline()
        return json.loads(line) if line else {"error": f"the version stopped with code {self.p.wait()}"}


SUPPLEMENTS = """ak_ssp al_ssp ca_state_supplement ca_capi co_oap co_state_supplement ct_ssp dc_ossp de_ssp fl_oss ga_ssp hi_oss ia_ssa id_aabd il_aabd in_ssp ks_sspp ky_ssp la_oss ma_state_supplement md_paa me_ssp mi_ssp mn_msa mo_ssp mt_ssp
nc_sa ne_aabd nh_ssp nj_ssp nm_ssi_state_supplement nv_oss ny_ssp oh_rss ok_ssp or_ssp pa_ssp ri_ssp sc_ssi_state_supplement sd_ssp tx_ssi_state_supplement ut_ssp va_ag vt_aabd wa_ssp wi_ssp wy_ssp""".split()
MAIN = """household_net_income household_market_income household_benefits household_state_benefits household_local_benefits household_health_benefits household_health_costs household_refundable_tax_credits
household_tax_before_refundable_credits income_tax state_income_tax employee_payroll_tax self_employment_tax snap medicaid medicaid_enrolled is_medicaid_eligible medicaid_category chip is_chip_eligible aca_ptc is_aca_ptc_eligible
basic_health_program ssi state_supplement snap_in_year ssi_in_year msp_in_year state_unemployment_insurance tanf child_care_subsidies wic free_school_meals reduced_price_school_meals liheap total_unemployment_compensation household_head_start_benefits commodity_supplemental_food_program
housing_assistance lifeline pell_grant msp part_d_low_income_subsidy medicare_part_b_premiums is_snap_eligible spm_unit_net_income""".split()


