"""Manufacturing expenditure in integer fen, independent of model billing."""


def amount(n):
    if type(n) is not int or not 0 <= n <= 99999999999:
        raise ValueError('预算必须为非负金额，最多 999999999.99 元')
    return n


def money(n):
    return ('-' if n < 0 else '')+f'{abs(n)//100}.{abs(n)%100:02d}'


def snapshot(book,step):
    if not book:
        return ''
    total=amount(book['total'])
    rows=book['rows']
    if not isinstance(rows,list) or len(rows)>1000:
        raise ValueError('单项目最多记录 1000 笔制作费用')
    spent=held=mine=0
    for r in rows:
        n=amount(r['amount'])
        if r['state']=='paid':
            spent+=n
        elif r['state']=='held':
            held+=n
            if r.get('step')==step['id']:
                mine+=n
        else:
            raise ValueError('费用状态应为已付或预留')
    free=total-spent-held
    return (f'制作经费（人民币元，不含 API 费用）：总预算 {money(total)}，已支付 {money(spent)}，'
            f'已预留 {money(held)}，剩余可用 {money(free)}。其中本步骤已预留 {money(mine)}，'
            f'其余步骤已预留 {money(held-mine)}。'+
            (f'当前超预算 {money(-free)} 元，请优先调整支出计划。' if free<0 else ''))


def instruction(summary):
    if not summary:return ''
    return ('\n【当前项目预算，以此处最新金额为准，覆盖历史和额外要求中的旧数字】\n'+summary+
            '\n本步优先使用本步预留，额外新增费用不得超过剩余可用，不挪用其他步骤预留。'
            '如需购置、加工、打印或试验，请列出数量、估算单价和小计，注明依据或待询价，'
            '说明可留给后续步骤的金额。超支时提出降本选项，不能牺牲必要安全要求。'
            '不要重复计算已有支出；估价不是扣款，不得修改账本。无制作费用的步骤不必列费用。')
