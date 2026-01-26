# New Features Guide

## 🎯 Overview

This guide covers the latest features added to the Security Design Review Assistant, enhancing it with enterprise-grade capabilities for professional security workflows.

## 📋 Features Covered

### 1. Document Selection from Connected Knowledge Bases
Enhance your security analysis by selecting documents directly from your organization's knowledge bases instead of just uploading files.

### 2. Indexed Document Count Display
Get comprehensive insights into your knowledge base with detailed statistics and document counts across all integrations.

### 3. Export Security Analysis (PDF/DOC) with Audience Customization
Generate professional security reports in PDF or DOCX format, customized for different audiences and stakeholders.

### 4. Metrics and Trends Dashboard
Visualize security review patterns, track improvement over time, and identify areas needing attention.

### 5. Save Analysis Output to Confluence Documents
Automatically save your security analysis to Confluence pages for team collaboration and knowledge sharing.

### 6. Create Jira Tickets for Risk Findings
Streamline remediation by creating Jira tickets directly from security findings with proper prioritization.

---

## 🚀 Quick Start

### Using Document Selection from Knowledge Bases

1. **Navigate to Upload Tab**: Go to the main page and click "Upload Document"
2. **Toggle Source**: Click "Select from Knowledge Base" instead of file upload
3. **Search Documents**: Use the search bar to find relevant documents
4. **Filter Results**: Apply security relevance filters or document type filters
5. **Select Document**: Click on a document to view details and select for analysis
6. **Proceed to Analysis**: Click "Use This Document for Analysis" to continue

### Viewing Indexed Document Counts

1. **Go to Knowledge Base Tab**: Navigate to the Knowledge Base section
2. **View Overview**: See the comprehensive statistics dashboard at the top
3. **Check Integration Status**: View connected sources and their document counts
4. **Monitor Index Health**: Review total documents and index size metrics

### Exporting Security Analysis

1. **Complete Analysis**: Run a security analysis on any document
2. **Click Export**: In the analysis results, click "Export Report"
3. **Choose Format**: Select PDF (for sharing) or DOCX (for editing)
4. **Select Audience**: Choose Executive, Technical, Security, or Compliance audience
5. **Customize Content**: Select which sections to include (summary, findings, threats, etc.)
6. **Generate Report**: Click "Export" to generate and download your report

### Using Metrics Dashboard

1. **Access Metrics**: Click the "Metrics & Trends" tab in the main navigation
2. **Select Time Range**: Choose from Last 30 Days, Last 90 Days, or Last Year
3. **View Key Metrics**: Review total analyses, confidence scores, and finding counts
4. **Analyze Trends**: Study charts for analysis volume and finding severity patterns
5. **Identify Risks**: Review top threat categories and high-risk components
6. **Track Progress**: Monitor improvements and patterns over time

### Saving to Confluence

1. **Complete Analysis**: Finish a security analysis to enable Confluence options
2. **Click Save to Confluence**: In analysis results, click "Save to Confluence"
3. **Select Space**: Choose the Confluence space where you want to save the analysis
4. **Configure Page**: Set page title and optionally specify a parent page
5. **Customize Content**: Choose which analysis sections to include
6. **Add Notes**: Include additional context or custom notes
7. **Create Page**: Click "Save to Confluence" to create the page
8. **Access Page**: Use the provided URL to view and share the Confluence page

### Creating Jira Tickets

1. **Complete Analysis**: Ensure you have security findings to create tickets for
2. **Click Create Jira Tickets**: In analysis results, click "Create Jira Tickets"
3. **Select Project**: Choose the Jira project for ticket creation
4. **Choose Findings**: Select which security findings to create tickets for
5. **Configure Priority**: Map severity levels to Jira priorities
6. **Set Assignee**: Optionally assign tickets to a team member
7. **Add Labels**: Include custom labels for better organization
8. **Create Tickets**: Click "Create Jira Tickets" to generate tickets
9. **Track Progress**: Use provided URLs to monitor ticket status in Jira

---

## 🔧 Advanced Configuration

### Knowledge Base Integration Setup

To use the document selection feature, you need:

1. **Connected Knowledge Base**: Configure at least one integration (Confluence, Notion, or SharePoint)
2. **Document Indexing**: Ensure documents are indexed and searchable
3. **Security Classification**: Documents should be classified for security relevance
4. **API Access**: Verify integration credentials are properly configured

### Export Customization

Advanced export options include:

- **Audience-Specific Content**: Different content depth and focus based on audience
- **Section Selection**: Include only relevant analysis sections
- **Custom Branding**: Add company logos and custom formatting
- **Batch Export**: Export multiple analyses at once
- **Scheduled Reports**: Automate regular report generation

### Metrics Configuration

Customize your metrics dashboard:

- **Custom Time Ranges**: Define specific date ranges for tracking
- **Custom Metrics**: Add organization-specific KPIs
- **Alert Thresholds**: Set up notifications for metric thresholds
- **Integration with Other Tools**: Connect to external monitoring systems

### Confluence Integration

Advanced Confluence features:

- **Template Selection**: Choose from different page templates
- **Space Permissions**: Verify write access to target spaces
- **Page Hierarchy**: Create child pages under specific parent pages
- **Content Formatting**: Use Confluence markup for rich formatting
- **Update Existing Pages**: Update previously created pages with new analysis

### Jira Integration

Advanced Jira capabilities:

- **Custom Workflows**: Trigger specific Jira workflows on ticket creation
- **Bulk Operations**: Create multiple tickets in batch operations
- **Custom Fields**: Use organization-specific custom fields
- **Integration Links**: Link tickets to related Confluence pages
- **Automated Updates**: Sync ticket status with analysis updates

---

## 🎨 Best Practices

### Document Selection

- **Use Specific Search Terms**: Search for specific technologies or components
- **Filter by Security Relevance**: Prioritize security-relevant documents
- **Review Document Metadata**: Check document types, dates, and sources
- **Select Recent Documents**: Choose the most recent and relevant documents
- **Cross-Reference Multiple Sources**: Compare information from different knowledge bases

### Export Optimization

- **Choose Right Audience**: Executive for leadership, Technical for developers
- **Include Relevant Sections**: Tailor content to audience needs
- **Use Consistent Formatting**: Maintain professional appearance across exports
- **Schedule Regular Exports**: Set up automated reporting for stakeholders
- **Version Control**: Keep track of different report versions

### Metrics Analysis

- **Review Trends Regularly**: Check metrics weekly for pattern identification
- **Focus on Critical Findings**: Prioritize reduction of critical and high findings
- **Track Team Performance**: Monitor analysis quality and confidence scores
- **Set Improvement Goals**: Use metrics to drive security improvements
- **Share Insights**: Distribute metrics findings with relevant stakeholders

### Integration Management

- **Test Integrations Regularly**: Verify Confluence and Jira connections
- **Monitor API Usage**: Track integration performance and limits
- **Maintain Credentials**: Update API keys and tokens as needed
- **Document Workflows**: Create guides for team integration usage
- **Backup Important Data**: Ensure critical analysis data is preserved

---

## 🛠️ Troubleshooting

### Common Issues

**Document Selection Issues:**
- No documents found in search results
- Integration credentials not working
- Documents not appearing in search
- Security relevance scoring not working

**Export Problems:**
- PDF generation failing
- DOCX formatting issues
- Large file downloads timing out
- Custom sections not appearing correctly

**Metrics Dashboard Issues:**
- Data not loading or displaying
- Incorrect time range filtering
- Charts not rendering properly
- Trends showing incorrect data

**Confluence Integration Issues:**
- Unable to connect to Confluence
- Page creation permissions errors
- Content formatting problems
- Space selection not working

**Jira Integration Issues:**
- Project list not loading
- Ticket creation failing
- Priority mapping not working
- Custom fields not being applied

### Solutions

**For Document Selection:**
1. Check integration configuration in Knowledge Base settings
2. Verify document indexing is complete
3. Refresh the document search index
4. Check API credentials and permissions
5. Try broader search terms

**For Export Issues:**
1. Check available disk space for large exports
2. Verify selected sections are compatible
3. Try different audience options
4. Check browser download settings
5. Use smaller time ranges for large analyses

**For Metrics Issues:**
1. Refresh the page and check time range selection
2. Verify backend API connectivity
3. Check browser console for JavaScript errors
4. Try different time range options
5. Clear browser cache and cookies

**For Confluence Issues:**
1. Verify Confluence API credentials are current
2. Check space permissions in Confluence
3. Test with a different target space
4. Verify parent page ID exists
5. Check Confluence service status

**For Jira Issues:**
1. Verify Jira API credentials and permissions
2. Check project access and permissions
3. Test with a different project
4. Verify custom field names and formats
5. Check Jira service status and rate limits

---

## 📞 Support

### Getting Help

If you encounter issues with any of the new features:

1. **Check Documentation**: Review the specific feature guides linked below
2. **Review Configuration**: Verify all integration settings are correct
3. **Check Logs**: Review application logs for error messages
4. **Test Isolation**: Try features individually to isolate issues
5. **Contact Support**: Reach out with specific error details and configuration

### Feature-Specific Guides

- **[Knowledge Base Setup Guide](KNOWLEDGE_BASE_SETUP.md)** - Integration configuration
- **[Export Guide](EXPORT_GUIDE.md)** - Detailed export customization
- **[Metrics Guide](METRICS_GUIDE.md)** - Analytics and dashboard usage
- **[Confluence Integration Guide](CONFLUENCE_INTEGRATION_GUIDE.md)** - Confluence setup
- **[Jira Integration Guide](JIRA_INTEGRATION_GUIDE.md)** - Jira configuration

### Community Resources

- **FAQ Section**: Check frequently asked questions for common issues
- **Best Practices**: Review security analysis recommendations
- **Examples**: Study example analyses and configurations
- **API Reference**: Review technical documentation for integrations

---

## 🚀 Next Steps

After mastering these new features:

1. **Explore Advanced Features**: Investigate custom rules and automation
2. **Integrate with Workflows**: Embed these features into your security processes
3. **Train Your Team**: Share knowledge with team members
4. **Provide Feedback**: Help improve the features with your suggestions
5. **Stay Updated**: Check for new features and improvements regularly

These new features transform the Security Design Review Assistant from a simple analysis tool into a comprehensive enterprise security platform with professional documentation, analytics, and integration capabilities.
