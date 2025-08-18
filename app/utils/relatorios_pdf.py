# ===============================
# 📁 utils/relatorios_pdf.py - PARTE 1
# ===============================

from reportlab.lib.pagesizes import A4, letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.platypus.flowables import PageBreak, KeepTogether
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from io import BytesIO
import os
from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, extract, or_
from ..models.obra import Obra, DespesaObra, EquipamentoObra, StatusObra, TipoServico
from ..models.expense import Expense
from ..models.category import Category

class RelatoriosPDF:
    
    def __init__(self):
        self.width, self.height = A4
        self.styles = getSampleStyleSheet()
        self.logo_path = "static/logo_arconset.png"
        
        # Estilos customizados
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=20,
            spaceAfter=30,
            textColor=colors.HexColor('#2E86AB'),
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        self.subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=self.styles['Heading2'],
            fontSize=14,
            spaceAfter=20,
            textColor=colors.HexColor('#A23B72'),
            alignment=TA_LEFT,
            fontName='Helvetica-Bold'
        )
        
        self.normal_style = ParagraphStyle(
            'CustomNormal',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceAfter=12,
            fontName='Helvetica'
        )
        
        self.small_style = ParagraphStyle(
            'SmallText',
            parent=self.styles['Normal'],
            fontSize=8,
            spaceAfter=6,
            fontName='Helvetica'
        )

    def _add_header(self, story, titulo, subtitulo=None):
        """Adiciona cabeçalho padrão aos relatórios"""
        
        # Logo (se existir)
        if os.path.exists(self.logo_path):
            try:
                logo = Image(self.logo_path, width=60*mm, height=20*mm)
                story.append(logo)
                story.append(Spacer(1, 10*mm))
            except:
                pass  # Se der erro, continua sem logo
        
        # Título da empresa
        story.append(Paragraph("🏗️ ARCONSET - GESTÃO DE OBRAS E DESPESAS", self.title_style))
        story.append(Paragraph(titulo, self.subtitle_style))
        
        if subtitulo:
            story.append(Paragraph(subtitulo, self.normal_style))
        
        # Data de geração
        data_geracao = f"Relatório gerado em: {datetime.now().strftime('%d/%m/%Y às %H:%M')}"
        story.append(Paragraph(data_geracao, self.small_style))
        story.append(Spacer(1, 15*mm))
        
        return story

    def _add_footer(self, canvas, doc):
        """Adiciona rodapé nas páginas"""
        canvas.saveState()
        canvas.setFont('Helvetica', 8)
        canvas.drawString(30*mm, 15*mm, f"ArconSet - Sistema de Gestão")
        canvas.drawRightString(self.width - 30*mm, 15*mm, f"Página {canvas.getPageNumber()}")
        canvas.restoreState()
    
    def gerar_relatorio_obra_completo(self, obra_id: int, db: Session) -> BytesIO:
        """📋 Relatório completo de uma obra específica"""
        
        # Buscar dados da obra
        obra = db.query(Obra).filter(Obra.id == obra_id).first()
        if not obra:
            raise ValueError("Obra não encontrada")
        
        # Buscar dados relacionados
        equipamentos = db.query(EquipamentoObra).filter(EquipamentoObra.obra_id == obra_id).all()
        despesas = db.query(DespesaObra).filter(DespesaObra.obra_id == obra_id).all()
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer, 
            pagesize=A4, 
            topMargin=20*mm,
            bottomMargin=25*mm,
            leftMargin=20*mm,
            rightMargin=20*mm
        )
        story = []
        
        # Cabeçalho
        titulo = f"RELATÓRIO COMPLETO - OBRA #{obra.id}"
        subtitulo = f"{obra.titulo}"
        story = self._add_header(story, titulo, subtitulo)
        
        # ===== SEÇÃO 1: INFORMAÇÕES GERAIS =====
        story.append(Paragraph("📋 INFORMAÇÕES GERAIS", self.subtitle_style))
        
        dados_obra = [
            ["Campo", "Informação"],
            ["Cliente:", obra.cliente_nome],
            ["Telefone:", obra.cliente_telefone or "-"],
            ["E-mail:", obra.cliente_email or "-"],
            ["Endereço:", obra.endereco_completo],
            ["Cidade:", obra.cidade],
            ["Tipo de Serviço:", obra.tipo_servico.value.replace('_', ' ').title()],
            ["Status:", obra.status.value.replace('_', ' ').title()],
            ["Prioridade:", obra.prioridade.title()],
            ["Técnico Responsável:", obra.tecnico_responsavel or "-"],
            ["Garantia:", f"{obra.garantia_meses} meses"],
        ]
        
        tabela_obra = Table(dados_obra, colWidths=[50*mm, 110*mm])
        tabela_obra.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2E86AB')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('BACKGROUND', (0, 1), (0, -1), colors.HexColor('#F0F8FF')),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 1), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        
        story.append(tabela_obra)
        story.append(Spacer(1, 15*mm))
        
        # ===== SEÇÃO 2: CRONOGRAMA =====
        story.append(Paragraph("📅 CRONOGRAMA", self.subtitle_style))
        
        cronograma_data = [
            ["Evento", "Data Prevista", "Data Real", "Status"],
            [
                "Orçamento", 
                obra.data_orcamento.strftime('%d/%m/%Y') if obra.data_orcamento else "-",
                obra.data_orcamento.strftime('%d/%m/%Y') if obra.data_orcamento else "-",
                "✅ Concluído"
            ],
            [
                "Início", 
                obra.data_inicio_prevista.strftime('%d/%m/%Y') if obra.data_inicio_prevista else "-",
                obra.data_inicio_real.strftime('%d/%m/%Y') if obra.data_inicio_real else "Pendente",
                "✅ Iniciado" if obra.data_inicio_real else "⏳ Aguardando"
            ],
            [
                "Conclusão", 
                obra.data_fim_prevista.strftime('%d/%m/%Y') if obra.data_fim_prevista else "-",
                obra.data_fim_real.strftime('%d/%m/%Y') if obra.data_fim_real else "Pendente",
                "✅ Finalizado" if obra.data_fim_real else "🔄 Em andamento"
            ],
        ]
        
        tabela_cronograma = Table(cronograma_data, colWidths=[40*mm, 35*mm, 35*mm, 40*mm])
        tabela_cronograma.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#27AE60')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')])
        ]))
        
        story.append(tabela_cronograma)
        story.append(Spacer(1, 15*mm))
        # ===== SEÇÃO 3: RESUMO FINANCEIRO =====
        story.append(Paragraph("💰 RESUMO FINANCEIRO", self.subtitle_style))
        
        total_despesas = sum([float(d.valor) for d in despesas])
        total_equipamentos = sum([float(eq.valor_total or 0) for eq in equipamentos])
        margem_real = float(obra.valor_orcado or 0) - total_despesas
        percentual_margem = (margem_real / float(obra.valor_orcado or 1)) * 100 if obra.valor_orcado else 0
        
        # Indicador visual da margem
        status_margem = "🟢 Positiva" if margem_real > 0 else "🔴 Negativa" if margem_real < 0 else "🟡 Zerada"
        
        valores_data = [
            ["Item", "Valor", "% do Total"],
            ["Valor Orçado", f"R$ {obra.valor_orcado:.2f}" if obra.valor_orcado else "-", "100%"],
            ["Valor Realizado", f"R$ {obra.valor_real:.2f}" if obra.valor_real else "-", 
             f"{(float(obra.valor_real or 0) / float(obra.valor_orcado or 1) * 100):.1f}%" if obra.valor_orcado else "-"],
            ["Mão de Obra", f"R$ {obra.valor_mao_obra:.2f}" if obra.valor_mao_obra else "-",
             f"{(float(obra.valor_mao_obra or 0) / float(obra.valor_orcado or 1) * 100):.1f}%" if obra.valor_orcado else "-"],
            ["Materiais", f"R$ {obra.valor_materiais:.2f}" if obra.valor_materiais else "-",
             f"{(float(obra.valor_materiais or 0) / float(obra.valor_orcado or 1) * 100):.1f}%" if obra.valor_orcado else "-"],
            ["Total Despesas", f"R$ {total_despesas:.2f}",
             f"{(total_despesas / float(obra.valor_orcado or 1) * 100):.1f}%" if obra.valor_orcado else "-"],
            ["Total Equipamentos", f"R$ {total_equipamentos:.2f}",
             f"{(total_equipamentos / float(obra.valor_orcado or 1) * 100):.1f}%" if obra.valor_orcado else "-"],
            ["Margem Real", f"R$ {margem_real:.2f}", f"{percentual_margem:.1f}%"],
            ["Status da Margem", status_margem, ""],
        ]
        
        tabela_valores = Table(valores_data, colWidths=[60*mm, 50*mm, 30*mm])
        tabela_valores.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F39C12')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            # Linha da margem com cor baseada no resultado
            ('BACKGROUND', (0, -2), (-1, -2), 
             colors.HexColor('#2ECC71') if margem_real > 0 else colors.HexColor('#E74C3C')),
            ('TEXTCOLOR', (0, -2), (-1, -2), colors.whitesmoke),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#F8F9FA')),
            ('TEXTCOLOR', (0, 1), (-1, -3), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, -2), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -3), [colors.white, colors.HexColor('#F8F9FA')])
        ]))
        
        story.append(tabela_valores)
        story.append(Spacer(1, 15*mm))
        
        # ===== SEÇÃO 4: EQUIPAMENTOS =====
        if equipamentos:
            story.append(Paragraph("🔧 EQUIPAMENTOS UTILIZADOS", self.subtitle_style))
            
            equip_headers = ["Equipamento", "Marca/Modelo", "Potência", "Qtd", "Valor Unit.", "Total", "Status"]
            equip_data = [equip_headers]
            
            total_equipamentos_valor = 0
            for eq in equipamentos:
                valor_total = float(eq.valor_total or 0)
                total_equipamentos_valor += valor_total
                
                equip_data.append([
                    eq.nome,
                    f"{eq.marca or ''} {eq.modelo or ''}".strip() or "-",
                    eq.potencia or "-",
                    str(eq.quantidade),
                    f"R$ {eq.valor_unitario:.2f}" if eq.valor_unitario else "-",
                    f"R$ {valor_total:.2f}",
                    eq.status.title()
                ])
            
            # Linha de total
            equip_data.append([
                "TOTAL", "", "", "", "", f"R$ {total_equipamentos_valor:.2f}", ""
            ])
            
            tabela_equipamentos = Table(equip_data, colWidths=[30*mm, 30*mm, 20*mm, 15*mm, 22*mm, 22*mm, 21*mm])
            tabela_equipamentos.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498DB')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#BDC3C7')),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#F8F9FA')])
            ]))
            
            story.append(tabela_equipamentos)
            story.append(Spacer(1, 15*mm))
            # ===== SEÇÃO 5: DESPESAS DETALHADAS =====
        if despesas:
            story.append(Paragraph("💸 DESPESAS DETALHADAS", self.subtitle_style))
            
            despesas_headers = ["Data", "Descrição", "Categoria", "Valor", "Nota Fiscal"]
            despesas_data = [despesas_headers]
            
            total_despesas_valor = 0
            for desp in despesas:
                valor = float(desp.valor)
                total_despesas_valor += valor
                
                despesas_data.append([
                    desp.data_despesa.strftime('%d/%m/%Y'),
                    desp.descricao[:35] + "..." if len(desp.descricao) > 35 else desp.descricao,
                    desp.categoria or "-",
                    f"R$ {valor:.2f}",
                    desp.nota_fiscal or "-"
                ])
            
            # Linha de total
            despesas_data.append([
                "", "TOTAL GERAL", "", f"R$ {total_despesas_valor:.2f}", ""
            ])
            
            tabela_despesas = Table(despesas_data, colWidths=[25*mm, 60*mm, 30*mm, 25*mm, 20*mm])
            tabela_despesas.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E74C3C')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#FFE4E1')),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (3, 0), (3, -1), 'RIGHT'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#F8F9FA')])
            ]))
            
            story.append(tabela_despesas)
            story.append(Spacer(1, 15*mm))
        
        # ===== SEÇÃO 6: OBSERVAÇÕES =====
        if obra.observacoes:
            story.append(Paragraph("📝 OBSERVAÇÕES", self.subtitle_style))
            story.append(Paragraph(obra.observacoes, self.normal_style))
            story.append(Spacer(1, 10*mm))
        
        # ===== SEÇÃO 7: ANÁLISE E CONCLUSÕES =====
        story.append(Paragraph("📊 ANÁLISE E CONCLUSÕES", self.subtitle_style))
        
        # Calcular indicadores
        prazo_previsto = None
        prazo_real = None
        if obra.data_inicio_prevista and obra.data_fim_prevista:
            prazo_previsto = (obra.data_fim_prevista - obra.data_inicio_prevista).days
        
        if obra.data_inicio_real and obra.data_fim_real:
            prazo_real = (obra.data_fim_real - obra.data_inicio_real).days
        
        conclusoes = []
        
        # Análise financeira
        if percentual_margem > 20:
            conclusoes.append("✅ Excelente margem de lucro")
        elif percentual_margem > 10:
            conclusoes.append("🟡 Margem de lucro adequada")
        elif percentual_margem > 0:
            conclusoes.append("🟠 Margem de lucro baixa")
        else:
            conclusoes.append("🔴 Obra com prejuízo")
        
        # Análise de prazo
        if prazo_previsto and prazo_real:
            if prazo_real <= prazo_previsto:
                conclusoes.append("✅ Obra entregue no prazo")
            elif prazo_real <= prazo_previsto * 1.1:
                conclusoes.append("🟡 Pequeno atraso na entrega")
            else:
                conclusoes.append("🔴 Atraso significativo na entrega")
        
        # Análise de status
        if obra.status == StatusObra.FINALIZADA:
            conclusoes.append("✅ Obra concluída com sucesso")
        elif obra.status == StatusObra.EM_ANDAMENTO:
            conclusoes.append("🔄 Obra em andamento")
        elif obra.status == StatusObra.PAUSADA:
            conclusoes.append("⏸️ Obra pausada - verificar motivos")
        
        for conclusao in conclusoes:
            story.append(Paragraph(f"• {conclusao}", self.normal_style))
        
        # Gerar PDF
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        buffer.seek(0)
        return buffer
    
    def gerar_relatorio_financeiro_consolidado(self, data_inicio: datetime, data_fim: datetime, 
                                             incluir_obras: bool, incluir_despesas_gerais: bool, 
                                             categoria_id: int, db: Session) -> BytesIO:
        """💼 Relatório Financeiro Consolidado"""
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20*mm, bottomMargin=25*mm)
        story = []
        
        # Cabeçalho
        titulo = "RELATÓRIO FINANCEIRO CONSOLIDADO"
        periodo = f"Período: {data_inicio.strftime('%d/%m/%Y')} a {data_fim.strftime('%d/%m/%Y')}"
        story = self._add_header(story, titulo, periodo)
        
        # ===== RESUMO EXECUTIVO =====
        story.append(Paragraph("📊 RESUMO EXECUTIVO", self.subtitle_style))
        
        # Calcular totais
        total_obras_orcado = 0
        total_obras_realizado = 0
        total_despesas_obras = 0
        total_despesas_gerais = 0
        
        if incluir_obras:
            # Obras no período
            obras_periodo = db.query(Obra).filter(
                and_(
                    Obra.data_orcamento >= data_inicio,
                    Obra.data_orcamento <= data_fim
                )
            ).all()
            
            total_obras_orcado = sum([float(obra.valor_orcado or 0) for obra in obras_periodo])
            total_obras_realizado = sum([float(obra.valor_real or 0) for obra in obras_periodo])
            
            # Despesas de obras
            despesas_obras = db.query(DespesaObra).join(Obra).filter(
                and_(
                    DespesaObra.data_despesa >= data_inicio,
                    DespesaObra.data_despesa <= data_fim
                )
            ).all()
            
            total_despesas_obras = sum([float(desp.valor) for desp in despesas_obras])
        
        if incluir_despesas_gerais:
            # Despesas gerais
            query_despesas = db.query(Expense).filter(
                and_(
                    Expense.expense_date >= data_inicio,
                    Expense.expense_date <= data_fim
                )
            )
            
            if categoria_id:
                query_despesas = query_despesas.filter(Expense.category_id == categoria_id)
            
            despesas_gerais = query_despesas.all()
            total_despesas_gerais = sum([float(desp.amount) for desp in despesas_gerais])
        
        # Cálculos consolidados
        receita_total = total_obras_realizado
        despesas_totais = total_despesas_obras + total_despesas_gerais
        resultado_liquido = receita_total - despesas_totais
        margem_liquida = (resultado_liquido / receita_total * 100) if receita_total > 0 else 0
        
        resumo_data = [
            ["Indicador", "Valor", "% da Receita"],
            ["Receita Total (Obras)", f"R$ {receita_total:,.2f}", "100,0%"],
            ["Despesas de Obras", f"R$ {total_despesas_obras:,.2f}", 
             f"{(total_despesas_obras/receita_total*100):.1f}%" if receita_total > 0 else "0%"],
            ["Despesas Gerais", f"R$ {total_despesas_gerais:,.2f}",
             f"{(total_despesas_gerais/receita_total*100):.1f}%" if receita_total > 0 else "0%"],
            ["Total de Despesas", f"R$ {despesas_totais:,.2f}",
             f"{(despesas_totais/receita_total*100):.1f}%" if receita_total > 0 else "0%"],
            ["Resultado Líquido", f"R$ {resultado_liquido:,.2f}", f"{margem_liquida:.1f}%"],
        ]
        
        tabela_resumo = Table(resumo_data, colWidths=[60*mm, 50*mm, 30*mm])
        tabela_resumo.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2C3E50')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('BACKGROUND', (0, -1), (-1, -1), 
             colors.HexColor('#27AE60') if resultado_liquido > 0 else colors.HexColor('#E74C3C')),
            ('TEXTCOLOR', (0, -1), (-1, -1), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#F8F9FA')])
        ]))
        
        story.append(tabela_resumo)
        story.append(Spacer(1, 15*mm))
        
        # Gerar PDF
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        buffer.seek(0)
        return buffer

    def gerar_relatorio_dashboard_mensal(self, mes: int, ano: int, db: Session) -> BytesIO:
        """📈 Relatório Dashboard Mensal"""
        
        # Calcular período do mês
        data_inicio = datetime(ano, mes, 1)
        if mes == 12:
            data_fim = datetime(ano + 1, 1, 1) - timedelta(days=1)
        else:
            data_fim = datetime(ano, mes + 1, 1) - timedelta(days=1)
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20*mm, bottomMargin=25*mm)
        story = []
        
        # Cabeçalho
        titulo = f"DASHBOARD MENSAL - {data_inicio.strftime('%B/%Y').upper()}"
        story = self._add_header(story, titulo)
        
        # ===== INDICADORES PRINCIPAIS =====
        story.append(Paragraph("📊 INDICADORES PRINCIPAIS", self.subtitle_style))
        
        # Buscar dados do mês
        obras_mes = db.query(Obra).filter(
            and_(
                extract('month', Obra.data_orcamento) == mes,
                extract('year', Obra.data_orcamento) == ano
            )
        ).all()
        
        obras_finalizadas = [o for o in obras_mes if o.status == StatusObra.FINALIZADA]
        obras_andamento = [o for o in obras_mes if o.status == StatusObra.EM_ANDAMENTO]
        
        receita_mes = sum([float(obra.valor_real or 0) for obra in obras_finalizadas])
        orcamento_mes = sum([float(obra.valor_orcado or 0) for obra in obras_mes])
        
        # Despesas do mês
        despesas_mes = db.query(Expense).filter(
            and_(
                extract('month', Expense.expense_date) == mes,
                extract('year', Expense.expense_date) == ano
            )
        ).all()
        
        total_despesas = sum([float(desp.amount) for desp in despesas_mes])
        resultado_mes = receita_mes - total_despesas
        
        indicadores_data = [
            ["Indicador", "Valor", "Meta", "Status"],
            ["Obras Cadastradas", str(len(obras_mes)), "15", 
             "✅" if len(obras_mes) >= 15 else "🔴"],
            ["Obras Finalizadas", str(len(obras_finalizadas)), "10", 
             "✅" if len(obras_finalizadas) >= 10 else "🔴"],
            ["Receita Realizada", f"R$ {receita_mes:,.2f}", "R$ 100.000", 
             "✅" if receita_mes >= 100000 else "🔴"],
            ["Total de Despesas", f"R$ {total_despesas:,.2f}", "R$ 70.000", 
             "✅" if total_despesas <= 70000 else "🔴"],
            ["Resultado do Mês", f"R$ {resultado_mes:,.2f}", "R$ 30.000", 
             "✅" if resultado_mes >= 30000 else "🔴"],
        ]
        
        tabela_indicadores = Table(indicadores_data, colWidths=[50*mm, 35*mm, 35*mm, 20*mm])
        tabela_indicadores.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495E')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')])
        ]))
        
        story.append(tabela_indicadores)
        story.append(Spacer(1, 15*mm))
        
        # Gerar PDF
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        buffer.seek(0)
        return buffer
    def gerar_relatorio_obras_status(self, status: StatusObra, db: Session) -> BytesIO:
        """📋 Relatório de obras por status"""
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20*mm, bottomMargin=25*mm)
        story = []
        
        # Cabeçalho
        titulo = f"RELATÓRIO DE OBRAS - {status.value.upper().replace('_', ' ')}"
        story = self._add_header(story, titulo)
        
        # Buscar obras
        obras = db.query(Obra).filter(Obra.status == status).order_by(
            Obra.prioridade, Obra.data_inicio_prevista
        ).all()
        
        if not obras:
            story.append(Paragraph("Nenhuma obra encontrada com este status.", self.normal_style))
        else:
            # Resumo geral
            total_obras = len(obras)
            valor_total = sum([float(obra.valor_orcado or 0) for obra in obras])
            
            story.append(Paragraph(f"📊 RESUMO: {total_obras} obras | Valor total: R$ {valor_total:,.2f}", self.subtitle_style))
            story.append(Spacer(1, 5*mm))
            
            # Tabela de obras
            headers = ["#", "Título", "Cliente", "Cidade", "Valor", "Previsão", "Prioridade"]
            data = [headers]
            
            for obra in obras:
                data.append([
                    str(obra.id),
                    obra.titulo[:30] + "..." if len(obra.titulo) > 30 else obra.titulo,
                    obra.cliente_nome[:25] + "..." if len(obra.cliente_nome) > 25 else obra.cliente_nome,
                    obra.cidade,
                    f"R$ {obra.valor_orcado:.2f}" if obra.valor_orcado else "-",
                    obra.data_fim_prevista.strftime('%d/%m/%Y') if obra.data_fim_prevista else "-",
                    obra.prioridade.upper()
                ])
            
            tabela = Table(data, colWidths=[15*mm, 45*mm, 40*mm, 25*mm, 25*mm, 25*mm, 20*mm])
            tabela.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495E')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')])
            ]))
            
            story.append(tabela)
        
        # Gerar PDF
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        buffer.seek(0)
        return buffer

    def gerar_relatorio_despesas_periodo(self, data_inicio: datetime, data_fim: datetime, 
                                       categoria_id: int, apenas_pagas: bool, db: Session) -> BytesIO:
        """💸 Relatório de despesas por período"""
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20*mm, bottomMargin=25*mm)
        story = []
        
        # Cabeçalho
        titulo = "RELATÓRIO DE DESPESAS POR PERÍODO"
        periodo = f"Período: {data_inicio.strftime('%d/%m/%Y')} a {data_fim.strftime('%d/%m/%Y')}"
        story = self._add_header(story, titulo, periodo)
        
        # Filtros aplicados
        filtros_texto = []
        if categoria_id:
            categoria = db.query(Category).filter(Category.id == categoria_id).first()
            filtros_texto.append(f"Categoria: {categoria.name if categoria else 'N/A'}")
        if apenas_pagas is not None:
            filtros_texto.append(f"Status: {'Apenas pagas' if apenas_pagas else 'Todas'}")
        
        if filtros_texto:
            story.append(Paragraph(f"Filtros aplicados: {' | '.join(filtros_texto)}", self.small_style))
            story.append(Spacer(1, 10*mm))
        
        # Buscar despesas do período
        query = db.query(Expense).filter(
            and_(
                Expense.expense_date >= data_inicio,
                Expense.expense_date <= data_fim
            )
        )
        
        if categoria_id:
            query = query.filter(Expense.category_id == categoria_id)
        
        if apenas_pagas is not None:
            query = query.filter(Expense.is_paid == apenas_pagas)
        
        despesas = query.order_by(Expense.expense_date.desc()).all()
        
        if not despesas:
            story.append(Paragraph("Nenhuma despesa encontrada no período.", self.normal_style))
        else:
            # Resumo
            total_valor = sum([float(desp.amount) for desp in despesas])
            despesas_pagas = [d for d in despesas if d.is_paid]
            valor_pago = sum([float(d.amount) for d in despesas_pagas])
            valor_pendente = total_valor - valor_pago
            
            resumo_data = [
                ["Resumo", "Quantidade", "Valor"],
                ["Total de Despesas", str(len(despesas)), f"R$ {total_valor:,.2f}"],
                ["Despesas Pagas", str(len(despesas_pagas)), f"R$ {valor_pago:,.2f}"],
                ["Despesas Pendentes", str(len(despesas) - len(despesas_pagas)), f"R$ {valor_pendente:,.2f}"],
            ]
            
            tabela_resumo = Table(resumo_data, colWidths=[50*mm, 30*mm, 40*mm])
            tabela_resumo.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E67E22')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')])
            ]))
            
            story.append(tabela_resumo)
            story.append(Spacer(1, 15*mm))
            
            # Despesas detalhadas
            story.append(Paragraph("💸 DESPESAS DETALHADAS", self.subtitle_style))
            
            despesas_headers = ["Data", "Título", "Categoria", "Valor", "Status", "Fornecedor"]
            despesas_data = [despesas_headers]
            
            for desp in despesas:
                status_pag = "✅ Paga" if desp.is_paid else "⏳ Pendente"
                
                despesas_data.append([
                    desp.expense_date.strftime('%d/%m/%Y'),
                    desp.title[:30] + "..." if len(desp.title) > 30 else desp.title,
                    desp.category.name if desp.category else "-",
                    f"R$ {desp.amount:,.2f}",
                    status_pag,
                    desp.supplier[:20] + "..." if desp.supplier and len(desp.supplier) > 20 else desp.supplier or "-"
                ])
            
            tabela_despesas = Table(despesas_data, colWidths=[25*mm, 40*mm, 30*mm, 25*mm, 25*mm, 35*mm])
            tabela_despesas.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#C0392B')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (3, 0), (3, -1), 'RIGHT'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')])
            ]))
            
            story.append(tabela_despesas)
        
        # Gerar PDF
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        buffer.seek(0)
        return buffer

    def gerar_relatorio_executivo_trimestral(self, trimestre: int, ano: int, db: Session) -> BytesIO:
        """👔 Relatório Executivo Trimestral"""
        
        # Calcular período do trimestre
        mes_inicio = (trimestre - 1) * 3 + 1
        mes_fim = trimestre * 3
        data_inicio = datetime(ano, mes_inicio, 1)
        
        if mes_fim == 12:
            data_fim = datetime(ano + 1, 1, 1) - timedelta(days=1)
        else:
            data_fim = datetime(ano, mes_fim + 1, 1) - timedelta(days=1)
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=15*mm, bottomMargin=20*mm)
        story = []
        
        # Cabeçalho executivo
        titulo = f"RELATÓRIO EXECUTIVO - Q{trimestre}/{ano}"
        story = self._add_header(story, titulo)
        
        # ===== SUMÁRIO EXECUTIVO =====
        story.append(Paragraph("🎯 SUMÁRIO EXECUTIVO", self.subtitle_style))
        
        # Buscar dados do trimestre
        obras_trimestre = db.query(Obra).filter(
            and_(
                Obra.data_orcamento >= data_inicio,
                Obra.data_orcamento <= data_fim
            )
        ).all()
        
        despesas_trimestre = db.query(Expense).filter(
            and_(
                Expense.expense_date >= data_inicio,
                Expense.expense_date <= data_fim
            )
        ).all()
        
        # Cálculos principais
        total_obras = len(obras_trimestre)
        obras_finalizadas = len([o for o in obras_trimestre if o.status == StatusObra.FINALIZADA])
        receita_total = sum([float(obra.valor_real or 0) for obra in obras_trimestre if obra.status == StatusObra.FINALIZADA])
        despesas_total = sum([float(desp.amount) for desp in despesas_trimestre])
        resultado_liquido = receita_total - despesas_total
        
        sumario_data = [
            ["KPI", f"Q{trimestre}/{ano}", "Resultado"],
            ["Obras Cadastradas", str(total_obras), ""],
            ["Obras Finalizadas", str(obras_finalizadas), ""],
            ["Receita (R$)", f"{receita_total:,.0f}", ""],
            ["Despesas (R$)", f"{despesas_total:,.0f}", ""],
            ["Resultado (R$)", f"{resultado_liquido:,.0f}", ""],
            ["Margem (%)", f"{(resultado_liquido/receita_total*100):.1f}%" if receita_total > 0 else "0%", ""],
        ]
        
        tabela_sumario = Table(sumario_data, colWidths=[50*mm, 50*mm, 50*mm])
        tabela_sumario.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2C3E50')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('BACKGROUND', (0, -2), (-1, -1), 
             colors.HexColor('#27AE60') if resultado_liquido > 0 else colors.HexColor('#E74C3C')),
            ('TEXTCOLOR', (0, -2), (-1, -1), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, -2), (-1, -1), 'Helvetica-Bold'),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -3), [colors.white, colors.HexColor('#F8F9FA')])
        ]))
        
        story.append(tabela_sumario)
        story.append(Spacer(1, 20*mm))
        
        # ===== ANÁLISE ESTRATÉGICA =====
        story.append(Paragraph("📈 ANÁLISE ESTRATÉGICA", self.subtitle_style))
        
        # Margem de lucro
        margem = (resultado_liquido/receita_total*100) if receita_total > 0 else 0
        if margem > 30:
            story.append(Paragraph("💰 <b>Margem excelente</b> - Posicionamento premium confirmado", self.normal_style))
        elif margem > 20:
            story.append(Paragraph("✅ <b>Margem saudável</b> - Operação eficiente", self.normal_style))
        elif margem > 10:
            story.append(Paragraph("🟡 <b>Margem adequada</b> - Oportunidades de otimização", self.normal_style))
        else:
            story.append(Paragraph("🔴 <b>Margem crítica</b> - Revisão urgente de custos", self.normal_style))
        
        # Recomendações
        story.append(Spacer(1, 10*mm))
        story.append(Paragraph("🎯 RECOMENDAÇÕES:", self.subtitle_style))
        story.append(Paragraph("• Implementar CRM para melhor gestão de leads", self.normal_style))
        story.append(Paragraph("• Desenvolver pacotes de serviços premium", self.normal_style))
        story.append(Paragraph("• Automatizar processos operacionais", self.normal_style))
        story.append(Paragraph("• Monitorar indicadores mensalmente", self.normal_style))
        
        # Gerar PDF
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        buffer.seek(0)
        return buffer

    def gerar_relatorio_analise_categorias(self, data_inicio: datetime, data_fim: datetime, db: Session) -> BytesIO:
        """📊 Relatório de Análise por Categorias"""
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20*mm, bottomMargin=25*mm)
        story = []
        
        # Cabeçalho
        titulo = "ANÁLISE POR CATEGORIAS"
        periodo = f"Período: {data_inicio.strftime('%d/%m/%Y')} a {data_fim.strftime('%d/%m/%Y')}"
        story = self._add_header(story, titulo, periodo)
        
        # Buscar despesas por categoria
        categorias_resumo = db.query(
            Category.name,
            func.sum(Expense.amount).label('total'),
            func.count(Expense.id).label('quantidade')
        ).join(Expense).filter(
            and_(
                Expense.expense_date >= data_inicio,
                Expense.expense_date <= data_fim
            )
        ).group_by(Category.name).order_by(func.sum(Expense.amount).desc()).all()
        
        if not categorias_resumo:
            story.append(Paragraph("Nenhuma despesa encontrada no período.", self.normal_style))
        else:
            total_geral = sum([float(cat.total) for cat in categorias_resumo])
            
            # Tabela de análise
            cat_headers = ["Categoria", "Valor", "% do Total", "Qtd", "Ticket Médio"]
            cat_data = [cat_headers]
            
            for cat in categorias_resumo:
                percentual = (float(cat.total) / total_geral * 100) if total_geral > 0 else 0
                ticket_medio = float(cat.total) / cat.quantidade if cat.quantidade > 0 else 0
                
                cat_data.append([
                    cat.name,
                    f"R$ {cat.total:,.2f}",
                    f"{percentual:.1f}%",
                    str(cat.quantidade),
                    f"R$ {ticket_medio:.2f}"
                ])
            
            tabela_categorias = Table(cat_data, colWidths=[50*mm, 35*mm, 25*mm, 20*mm, 30*mm])
            tabela_categorias.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#9B59B6')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')])
            ]))
            
            story.append(tabela_categorias)
        
        # Gerar PDF
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        buffer.seek(0)
        return buffer

    def gerar_relatorio_obras_periodo(self, data_inicio: datetime, data_fim: datetime, 
                                     status: StatusObra, tipo_servico: TipoServico, 
                                     cidade: str, db: Session) -> BytesIO:
        """📅 Relatório de Obras por Período"""
        
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20*mm, bottomMargin=25*mm)
        story = []
        
        # Cabeçalho
        titulo = "RELATÓRIO DE OBRAS POR PERÍODO"
        periodo = f"Período: {data_inicio.strftime('%d/%m/%Y')} a {data_fim.strftime('%d/%m/%Y')}"
        story = self._add_header(story, titulo, periodo)
        
        # Aplicar filtros
        query = db.query(Obra).filter(
            and_(
                Obra.data_orcamento >= data_inicio,
                Obra.data_orcamento <= data_fim
            )
        )
        
        if status:
            query = query.filter(Obra.status == status)
        if tipo_servico:
            query = query.filter(Obra.tipo_servico == tipo_servico)
        if cidade:
            query = query.filter(Obra.cidade.ilike(f"%{cidade}%"))
        
        obras = query.order_by(Obra.data_orcamento.desc()).all()
        
        if not obras:
            story.append(Paragraph("Nenhuma obra encontrada no período.", self.normal_style))
        else:
            # Resumo
            total_obras = len(obras)
            valor_total = sum([float(obra.valor_orcado or 0) for obra in obras])
            
            story.append(Paragraph(f"📊 RESUMO: {total_obras} obras | Valor total: R$ {valor_total:,.2f}", self.subtitle_style))
            story.append(Spacer(1, 10*mm))
            
            # Tabela simples
            headers = ["Data", "Obra", "Cliente", "Valor"]
            data = [headers]
            
            for obra in obras:
                data.append([
                    obra.data_orcamento.strftime('%d/%m/%Y') if obra.data_orcamento else "-",
                    obra.titulo[:40] + "..." if len(obra.titulo) > 40 else obra.titulo,
                    obra.cliente_nome[:35] + "..." if len(obra.cliente_nome) > 35 else obra.cliente_nome,
                    f"R$ {obra.valor_orcado:,.0f}" if obra.valor_orcado else "-"
                ])
            
            tabela = Table(data, colWidths=[25*mm, 60*mm, 50*mm, 30*mm])
            tabela.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#16A085')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (-1, 0), (-1, -1), 'RIGHT'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')])
            ]))
            
            story.append(tabela)
        
        # Gerar PDF
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        buffer.seek(0)
        return buffer