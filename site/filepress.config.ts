import { defineFilepressConfig } from 'getfilepress';

const github = 'https://github.com/Catalyst-Forge-LLC/jjm';

export default defineFilepressConfig({
	title: 'JJM',
	description: "Use a small CPU model for routine decisions. Route low scores to a larger local model and keep a record of both judgments.",
	tagline: 'Local decision routing.',
	lede: "Intelligent local routing for developers · alpha",
	url: 'https://jjm.dev',
	author: 'Catalyst Forge LLC',
	logo: '/wordmark.svg',
	ogImage: '/og.png',
	homePage: 'about',
	nav: [
		{ label: 'Home', href: '/' },
		{ label: 'Routing', href: '/routing' },
		{ label: 'Benchmark', href: '/routing-benchmark' },
		{ label: 'CPU backend', href: '/tfidf' },
		{ label: 'GitHub', href: github, icon: 'github' }
	],
	footerLinks: [
		{ label: 'See the rest of the Catalyst Forge shelf.', href: 'https://catalystforge.com/tools/' },
		{ label: 'GitHub', href: github, icon: 'github' }
	]
});
